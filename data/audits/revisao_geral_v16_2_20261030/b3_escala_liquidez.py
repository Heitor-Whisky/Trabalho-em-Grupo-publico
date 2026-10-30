"""Revisão geral (só leitura): transições de escala não corrigidas contra a base, saltos do ativo, nível de liquidez, primeira versão."""
import json
from pathlib import Path

import polars as pl

B = Path("data/exports/mestrado_didatico_v16_2_20261030")
X = Path("data/exports/v16_2_20261030")
pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(190)
pl.Config.set_tbl_rows(45)
pl.Config.set_fmt_str_lengths(56)
b = pl.read_parquet(B / "base_principal.parquet").with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f"))
t = pl.read_parquet(X / "qualidade/painel_escala_transicoes.parquet")
print(t.group_by("status").agg(pl.len(), pl.col("company_id").n_unique().alias("cias")))
nc = t.filter(pl.col("status").str.contains("not_corrected"))
print("cias não corrigidas", nc["company_id"].n_unique(), "na base", b.filter(pl.col("company_id").is_in(nc["company_id"].unique().to_list()))["company_id"].n_unique())
s = b.sort("company_id", "reference_date").with_columns(
    (pl.col("ln_assets") - pl.col("ln_assets").shift(1).over("company_id")).alias("d_ln"),
    pl.col("reference_date").shift(1).over("company_id").alias("ref_ant"))
j = s.filter(pl.col("d_ln").abs() > 2.0).select("name", "f", "ref_ant", "reference_date", "d_ln", "roa_pct", "equity_assets_pct", "complete_mercado", "salto_ativo").sort("d_ln")
print("saltos > e^2 (7,4x) entre linhas consecutivas", j.height)
print(j)
print("ROA extremo", b.filter(pl.col("roa_pct").abs() > 500).select("name", "f", "roa_pct", "equity_assets_pct", "ln_assets").sort("roa_pct").head(14))
print("cortes por escala no painel p/ cias da base (ativo < 1 mi com mediana alta)")
print("--- liquidez")
for c in ("selection_tier", "liquidity_tier", "candidate_count"):
    if c in b.columns:
        print(c, b.group_by(c).len().sort("len", descending=True).head(6).to_dicts())
print([c for c in b.columns if "tier" in c or "liquid" in c or "presence" in c or "volume" in c][:18])
print("--- amostras estimadas")
e = json.loads(Path("examples/estimate_v16_2.json").read_text("utf8"))
print({k: (v if len(json.dumps(v)) < 500 else f"<{len(json.dumps(v))}>") for k, v in e.items()})
for k, v in e.items():
    if "amostra" in k or "sample" in k:
        print(k, json.dumps(v, ensure_ascii=False)[:1500])
