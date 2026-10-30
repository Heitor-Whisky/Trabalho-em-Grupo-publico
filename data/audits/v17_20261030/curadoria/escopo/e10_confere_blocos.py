"""Caso 4: reconfere os blocos do detector em TODAS as contas liberadas (as candidatas só têm as contas do dicionário) e guarda a soma do individual e a linha principal.
Saída: zerados_blocos_conferidos.parquet."""
from comum import *
import glob
z = pl.read_parquet(OUT / "zerados_detector.parquet").filter(pl.col("n_rule_rows") > 0)
docs = sorted(set(z["document_id"].to_list()))
parts = []
for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
    lf = pl.scan_parquet(path)
    names = lf.collect_schema().names()
    if "canonical_id" not in names or "exercise_order" not in names:
        continue
    parts.append(lf.filter(pl.col("document_id").cast(pl.String).is_in(docs)).select("canonical_id", "company_id", pl.col("document_id").cast(pl.String), "statement_type", "account_code", "consolidated",
                 pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10), "exercise_order", pl.col("analytic_value").cast(pl.Float64).alias("v"), "equity_column").collect())
r = pl.concat(parts, how="vertical_relaxed").unique("canonical_id")
print(r.height)
r = r.filter(pl.col("equity_column").is_null() & ~pl.col("account_code").str.starts_with("3.99"))
keys = ["document_id", "statement_type", "start_date", "end_date", "exercise_order"]
c = r.filter(pl.col("consolidated")).group_by(keys).agg(pl.len().alias("c_contas"), (pl.col("v").fill_null(0).abs() > 0).sum().alias("c_nao_zero"), pl.col("v").abs().sum().alias("c_soma"))
i = r.filter(~pl.col("consolidated")).group_by(keys).agg(pl.len().alias("i_contas"), (pl.col("v").fill_null(0).abs() > 0).sum().alias("i_nao_zero"),
                                                         pl.col("v").filter(pl.col("account_code").is_in(["1", "2", "3.01", "6.01", "7.01"])).first().alias("i_principal"))
o = z.join(c, on=keys, how="left", nulls_equal=True).join(i, on=keys, how="left", nulls_equal=True)
o.write_parquet(OUT / "zerados_blocos_conferidos.parquet")
print(o.filter(pl.col("c_nao_zero") > 0).select("company_id", *keys, "n_rule_rows", "c_contas", "c_nao_zero", "c_soma", "i_nao_zero", "i_principal").to_pandas().to_string(max_colwidth=14))
print(o.filter(pl.col("c_contas").is_null()).height, o.height)
