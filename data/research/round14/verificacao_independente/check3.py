import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import polars as pl
from common import ROOT, R14, full_sheet, cache, selection

pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(60)
pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)
SAME = ["02", "05", "06", "07", "08", "58"]
sel = selection()
sixty = sel.filter(~pl.col("included"))["company_id"].to_list()
s277 = sel.filter(pl.col("included"))["company_id"].to_list()
sh = full_sheet().filter(pl.col("cid").is_in(sixty + s277))
q = cache()
kq = sh.select("cid", "ticker", "isin").unique().join(q, on=["ticker", "isin"])

# 713/715 reproduction (BDI-02 windows, 2011-2025)
b = kq.filter((pl.col("bdi") == "02") & pl.col("date").dt.year().is_between(2011, 2025)).select("cid", "ticker", "isin", "date").unique().sort("cid", "ticker", "isin", "date")
w02 = (b.with_columns(((pl.col("date") - pl.col("date").shift().over("cid", "ticker", "isin")).dt.total_days().gt(365).fill_null(True)).cast(pl.Int64)
                      .cum_sum().over("cid", "ticker", "isin").alias("w"))
       .group_by("cid", "ticker", "isin", "w").agg(pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao")))
miss = sh.join(w02, on=["cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao"], how="anti")
print("sheet rows", sh.height, "not reproduced", miss.height); print(miss.select("cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao"))
print(w02.join(miss.select("cid", "ticker", "isin").unique(), on=["cid", "ticker", "isin"]).sort("primeiro_pregao"))
print("cos of the misses in 277?", miss["cid"].is_in(s277).all())
extra = w02.join(sh, on=["cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao"], how="anti")
print("BDI-02 windows not in sheet:", extra.height); print(extra)

# outside quotes: distance to the nearest original interval of the same key (window-limit vs separate period)
iv = sh.select("cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
core = kq.filter(pl.col("date").dt.year().is_between(2011, 2025)).with_row_index("r")
ins = core.join(iv, on=["cid", "ticker", "isin"]).filter(pl.col("date").is_between("primeiro_pregao", "ultimo_pregao"))["r"].unique()
out = core.filter(~pl.col("r").is_in(ins.implode()) & pl.col("cid").is_in(sixty))
dist = out.join(iv, on=["cid", "ticker", "isin"], how="left").with_columns(
    pl.when(pl.col("date") < pl.col("primeiro_pregao")).then((pl.col("primeiro_pregao") - pl.col("date")).dt.total_days())
    .otherwise((pl.col("date") - pl.col("ultimo_pregao")).dt.total_days()).alias("dd"))
keys_wo_iv = dist.filter(pl.col("primeiro_pregao").is_null()).height
dd = dist.group_by("cid", "ticker", "isin", "date").agg(pl.col("dd").min())
print("outside quotes of keys with no sheet interval:", keys_wo_iv)
# runs of outside quotes not touching any original interval within 365 days
far = dd.filter(pl.col("dd") > 365).group_by("cid").agg(pl.len().alias("quotes_far"), pl.col("ticker").unique().sort().str.join(" "),
                                                       pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"))
rep = pl.read_csv(R14 / "reavaliacao_60.csv", try_parse_dates=True)
print("companies with outside quotes > 365 d from every original interval of their key:")
print(far.join(rep.select(pl.col("company_id").alias("cid"), "classe", "fora_das_janelas", "linhas_estimadas"), on="cid", how="left").sort("cid"))

# Check 3: last trade per BDI (2010-2026) for the recovered and named companies
rec = rep.filter(pl.col("decisao") != "manter_excluida")
lt = kq.filter(pl.col("bdi").is_in(SAME)).group_by("cid", "bdi").agg(pl.col("date").max().alias("last")).pivot(on="bdi", index="cid", values="last")
lt = lt.with_columns(pl.max_horizontal([c for c in lt.columns if c != "cid"]).alias("last_any"))
t = rec.select(pl.col("company_id").alias("cid"), pl.col("name").str.slice(0, 28), "linhas_estimadas", "primeira_data", "ultima_data").join(lt, on="cid", how="left")
t = t.with_columns((pl.col("ultima_data").dt.offset_by("3mo").dt.month_end()).alias("exit_target"))
print("recovered with estimated rows whose exit target (next quarter-end) is after the last same-security trade:")
print(t.filter(pl.col("ultima_data").is_not_null() & (pl.col("exit_target") > pl.col("last_any"))).sort("cid"))
names = ["BR_CVM_017914", "BR_CVM_022500", "BR_CVM_011207", "BR_CVM_020168", "BR_CVM_027740", "BR_CVM_010472"]
print("named companies, last trade by BDI:")
print(t.filter(pl.col("cid").is_in(names)))
# per-BDI trading counts by year after the last BDI-02 trade for the named companies
for c in names:
    g = kq.filter(pl.col("cid") == c)
    l02 = g.filter(pl.col("bdi") == "02")["date"].max()
    print(c, "last BDI02", l02, g.filter(pl.col("date") > l02).group_by(pl.col("date").dt.year().alias("y"), "bdi", "ticker").agg(
        pl.len(), pl.col("date").max().alias("last"), pl.col("close").median().alias("median_close")).sort("y", "ticker").to_dicts())
# PRIO Forte keys
print(kq.filter(pl.col("cid") == "BR_CVM_027740").group_by("ticker", "isin", "bdi").agg(pl.len(), pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1")).sort("d0"))
print(sh.filter(pl.col("cid") == "BR_CVM_027740"))
