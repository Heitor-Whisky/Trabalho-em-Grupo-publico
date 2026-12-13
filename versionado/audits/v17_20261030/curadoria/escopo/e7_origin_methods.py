"""Caso 8: lista origin_methods de accepted_quarters.dfc_method_guard: canonical_id -> DFC_MI/DFC_MD nos 13 escopos excluídos da invariância.
Saídas: origin_methods.json (settings prontos: version, exclude, origin_methods) e origin_methods.parquet."""
from comum import *
cfg = json.loads((A16 / "current_config_v16.json").read_text("utf8"))
exclude = cfg["method_invariant_cash_flow_totals"]["exclude"]
companies = sorted({e["company_id"] for e in exclude})
parts = []
for f in FILES:
    parts.append(pl.scan_parquet(f).filter(pl.col("company_id").is_in(companies) & pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]))
                 .select("canonical_id", "company_id", "consolidated", "statement_type", "account_code", "document_id", "reference_date", "end_date",
                         pl.lit("reapresentado" not in f.name).alias("pit"), pl.lit(f.name).alias("file")).collect())
frame = pl.concat(parts)
scopes = pl.DataFrame(exclude)
frame = frame.join(scopes, on=["company_id", "consolidated"], how="semi")
if frame.group_by("canonical_id").agg(pl.col("statement_type").n_unique().alias("n")).filter(pl.col("n") > 1).height:
    raise ValueError("canonical_id com dois métodos")
per_stage = frame.group_by("file").agg(pl.col("canonical_id").n_unique().alias("ids"))
print(per_stage.sort("file"))
u = frame.sort("pit", descending=True).unique("canonical_id", keep="first", maintain_order=True).sort("company_id", "consolidated", "document_id", "account_code", "canonical_id")
print(u.height, u.group_by("company_id", "consolidated").agg(pl.len(), pl.col("statement_type").value_counts()).sort("company_id", "consolidated").to_pandas().to_string())
print(u.filter(pl.col("pit")).height, u.group_by("statement_type").len())
u.select("canonical_id", "company_id", "consolidated", "statement_type", "account_code", "document_id", "reference_date", "end_date", "pit").write_parquet(OUT / "origin_methods.parquet")
(OUT / "origin_methods.json").write_text(json.dumps({"version": "v17-20261030", "exclude": exclude, "origin_methods": dict(zip(u["canonical_id"], u["statement_type"]))}, ensure_ascii=False, indent=0), encoding="utf8")
