"""Caso 8: as origens dos fluxos de DFC de rotas aceitas nos escopos excluídos estão no mapa? Por companhia, com scan filtrado do analytical_long."""
from comum import *
m = pl.read_parquet(OUT / "origin_methods.parquet").select("canonical_id", "statement_type", "consolidated")
cfg = json.loads((A16 / "current_config_v16.json").read_text("utf8"))
companies = sorted({e["company_id"] for e in cfg["method_invariant_cash_flow_totals"]["exclude"]})
tot = []
for c in companies:
    x = (pl.scan_parquet(LONG).filter((pl.col("company_id") == c) & pl.col("variable").is_in(["cfo_quarter", "cfo_ttm", "capex_ppe_quarter", "capex_ppe_ttm", "dfc_dda_quarter", "dfc_dda_ttm"]))
         .select("variable", "canonical_components", "consolidated").collect().explode("canonical_components").rename({"canonical_components": "canonical_id", "consolidated": "cons_cell"}).drop_nulls("canonical_id"))
    ids = x.select("canonical_id", "cons_cell").unique()
    j = ids.join(m, on="canonical_id", how="left")
    a = pl.concat([pl.scan_parquet(f).filter(pl.col("company_id") == c).select("canonical_id", "statement_type").collect() for f in FILES]).unique("canonical_id")
    k = j.select("canonical_id", "cons_cell", pl.col("statement_type").alias("metodo")).join(a, on="canonical_id", how="left")
    print(c, "ids", ids.height, "no_mapa", k["metodo"].is_not_null().sum(), "nao_candidata", k["statement_type"].is_null().sum(), "dfc_fora_do_mapa", k.filter(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]) & pl.col("metodo").is_null()).select("cons_cell").to_series().value_counts().to_dicts(), flush=True)
