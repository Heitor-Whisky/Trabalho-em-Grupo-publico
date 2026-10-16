import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import polars as pl
from common import ROOT, R14, full_sheet, selection
pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)
sel = selection(); sixty = sel.filter(~pl.col("included"))["company_id"].to_list()
rev = pl.read_parquet(R14 / "intervalos_revisados.parquet").filter(pl.col("company_id").is_in(sixty))
sh = full_sheet().select(pl.col("cid").alias("company_id"), "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
j = rev.join(sh, on=["company_id", "ticker", "isin"], how="left").with_columns(
    ((pl.col("primeiro_pregao") <= pl.col("end")) & (pl.col("ultimo_pregao") >= pl.col("start"))).fill_null(False).alias("ov"))
det = j.group_by("company_id", "ticker", "isin", "window", "start", "end", "days").agg(pl.col("ov").any()).filter(~pl.col("ov"))
rep = pl.read_csv(R14 / "reavaliacao_60.csv").select("company_id", "classe", "linhas_estimadas")
print("revised windows of the 60 that overlap no sheet interval of their key (detached special-status periods):")
print(det.join(rep, on="company_id", how="left").sort("company_id", "start"))
