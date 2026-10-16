import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import polars as pl
from common import ROOT, R14, full_sheet, selection
pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)
sel = selection(); sixty = sel.filter(~pl.col("included"))["company_id"].to_list(); s277 = sel.filter(pl.col("included"))["company_id"].to_list()
rev = pl.read_parquet(R14 / "intervalos_revisados.parquet")
# successions: a key of the company starting within 60 days after another key of the same company ends (and the earlier key never trades again)
k = rev.group_by("company_id", "ticker", "isin").agg(pl.col("start").min(), pl.col("end").max())
p = k.join(k, on="company_id", suffix="_b").filter((pl.col("ticker") + pl.col("isin")) != (pl.col("ticker_b") + pl.col("isin_b")))
p = p.with_columns((pl.col("start_b") - pl.col("end")).dt.total_days().alias("gap")).filter(pl.col("gap").is_between(0, 60) & (pl.col("start_b") > pl.date(2011, 1, 31)))
p = p.with_columns(pl.col("company_id").is_in(sixty).alias("is60"))
print(p.select("is60", "company_id", "ticker", "isin", "end", "ticker_b", "isin_b", "start_b", "gap").sort("is60", "company_id"))
print(p.group_by("is60").agg(pl.col("company_id").n_unique()))
v = pl.scan_parquet(ROOT / "data/exports/v10f_20261002/painel_fundamentos.parquet").select("company_id").unique().collect()
print("v10f panel companies:", v.height, "of the 60 in panel:", v.filter(pl.col("company_id").is_in(sixty)).height)
c = pl.read_csv(ROOT / "data/audits/formacao_v8_20261002/candidatos/candidatos.csv", infer_schema_length=0)
print("277 candidates with predecessor lineage:", c.filter(pl.col("predecessor_ticker").is_not_null())["company_id"].n_unique())
