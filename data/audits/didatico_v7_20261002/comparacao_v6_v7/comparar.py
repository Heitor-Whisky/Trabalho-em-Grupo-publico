"""Base v7 x v6: datas antigas idênticas, a data nova de 30/06/2026 e a sensibilidade ao papel mais negociado.

Executar da raiz: python data/audits/didatico_v7_20261002/comparacao_v6_v7/comparar.py -> resumo.json, papel_por_volume.csv
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
a = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v6_classe_on_20261002/base_principal.parquet")
b = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v7_20261002/base_principal.parquet")
old = b.filter(pl.col("formation_date").cast(pl.Date) <= pl.date(2026, 3, 31))
# Columns computed from the cross-section of each date or from the sample size are not row facts; compare the rest.
skip = {c for c in a.columns if "_winsor" in c}
cols = [c for c in a.columns if c in b.columns and c not in skip]
same_rows = old.height == a.height and old.select("estimation_id").sort("estimation_id").equals(a.select("estimation_id").sort("estimation_id"))
same_cells = old.select(cols).sort("estimation_id").equals(a.select(cols).sort("estimation_id"))
winsor_same = old.select(["estimation_id"] + sorted(skip & set(b.columns))).sort("estimation_id").equals(a.select(["estimation_id"] + sorted(skip)).sort("estimation_id"))
new = b.filter(pl.col("formation_date").cast(pl.Date) == pl.date(2026, 6, 30))
d = b.filter(pl.col("alt_differs"))
by = d.group_by("name", "ticker", "alt_ticker").agg(pl.len().alias("linhas"), (pl.col("return_volume_first_pct") - pl.col("return_future_pct")).abs().median().alias("dif_abs_mediana_pp")).sort("linhas", descending=True)
by.write_csv(O / "papel_por_volume.csv")
summary = {"v6": a.height, "v7": b.height, "datas_antigas_mesmas_linhas": same_rows, "datas_antigas_mesmas_celulas": same_cells,
           "winsorizacao_por_data_igual_nas_datas_antigas": winsor_same,
           "nova_data_2026_06_30": {"linhas": new.height, "companhias": new["company_id"].n_unique(), "idade_mediana_dias": new["statement_age_days"].median()},
           "papel_por_volume": {"linhas_com_papel_diferente": d.height, "companhias": d["company_id"].n_unique(),
                                "classe_do_papel_por_volume": d.group_by("alt_share_class").len().sort("len", descending=True).to_dicts(),
                                "correlacao_retornos_todas_as_linhas": b.select(pl.corr("return_future_pct", "return_volume_first_pct")).item(),
                                "correlacao_nas_linhas_diferentes": d.select(pl.corr("return_future_pct", "return_volume_first_pct")).item(),
                                "dif_abs_mediana_pp_nas_linhas_diferentes": d.select((pl.col("return_volume_first_pct") - pl.col("return_future_pct")).abs().median()).item(),
                                "retorno_alternativo_ausente": int(b["return_volume_first_pct"].is_null().sum())}}
(O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
print(json.dumps(summary, ensure_ascii=False, default=str)); print(by.head(10))
