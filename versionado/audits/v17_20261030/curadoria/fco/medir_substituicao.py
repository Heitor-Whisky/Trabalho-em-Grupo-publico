"""Só leitura: substituir o FCO TTM pela ponte (base única no mesmo documento) resolve as linhas marcadas?
Gabarito externo: o FCO TTM reapresentado do painel, que serve para validar e nunca para entrar na base (usa informação posterior).
Erro medido em pontos percentuais do ativo médio, contra o reapresentado, para o valor atual e para a ponte.
"""
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
pl.Config.set_tbl_cols(13)
pl.Config.set_tbl_width_chars(190)
pl.Config.set_tbl_rows(70)
pl.Config.set_fmt_str_lengths(26)
d = pl.read_csv(O / "decisoes.csv", infer_schema_length=0)
print(d.columns)
num = ["cfo_ttm", "ponte"]
d = d.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in num])
p = pl.read_parquet("data/exports/v16_2_20261030/painel_fundamentos.parquet")
rest = [c for c in p.columns if c.startswith("cfo_ttm") and "restated" in c]
print(rest)
col = "cfo_ttm_restated"
p = p.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), col, "assets_average" if "assets_average" in p.columns else "assets")
ativo = p.columns[-1]
x = d.join(p, on=["company_id", "reference_date"], how="left").with_columns(
    ((pl.col("cfo_ttm") - pl.col(col)) / pl.col(ativo) * 100).abs().alias("erro_atual_pp"),
    ((pl.col("ponte") - pl.col(col)) / pl.col(ativo) * 100).abs().alias("erro_ponte_pp"),
    ((pl.col("cfo_ttm") - pl.col("ponte")) / pl.col(ativo) * 100).abs().alias("dif_pp"))
x = x.with_columns((pl.col("erro_ponte_pp") < pl.col("erro_atual_pp")).alias("ponte_melhor"))
print(x.select("ticker", "formation_date", "classe", "decisao", "cfo_ttm", "ponte", col, "erro_atual_pp", "erro_ponte_pp").sort("classe", "ticker", "formation_date"))
r = x.filter(pl.col(col).is_not_null()).group_by("classe").agg(pl.len().alias("n"), pl.col("ponte_melhor").sum().alias("ponte_melhor"), pl.col("erro_atual_pp").median().alias("mediana_atual"),
                                                                pl.col("erro_ponte_pp").median().alias("mediana_ponte"), pl.col("erro_atual_pp").max().alias("max_atual"), pl.col("erro_ponte_pp").max().alias("max_ponte"))
print(r.sort("classe"))
print("sem reapresentado", x.filter(pl.col(col).is_null()).group_by("classe").len())
x.write_csv(O / "medicao_substituicao.csv")
(O / "medicao_substituicao.json").write_text(json.dumps(r.to_dicts(), ensure_ascii=False, indent=1), encoding="utf8")
