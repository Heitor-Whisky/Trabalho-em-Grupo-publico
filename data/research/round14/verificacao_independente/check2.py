import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import polars as pl
from common import ROOT, R14, full_sheet, cache, selection

pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)

sel = selection()
sixty = sel.filter(~pl.col("included"))["company_id"].to_list()
s277 = sel.filter(pl.col("included"))["company_id"].to_list()
ids = set(sixty) | set(s277)
sh = full_sheet()
print("sheet rows", sh.height, "companies", sh["cid"].n_unique(), "null isin", sh["isin"].null_count())

# key ownership in the full sheet
own_ti = sh.group_by("ticker", "isin").agg(pl.col("cid").unique().alias("owners"))
print("(ticker,isin) with >1 company in full sheet:", own_ti.filter(pl.col("owners").list.len() > 1).height)
print(own_ti.filter(pl.col("owners").list.len() > 1))
own_i = sh.group_by("isin").agg(pl.col("cid").unique().alias("owners_isin"))
print("isin with >1 company:", own_i.filter(pl.col("owners_isin").list.len() > 1))
own_t = sh.group_by("ticker").agg(pl.col("cid").unique().alias("owners_ticker"))
print("tickers with >1 company:", own_t.filter(pl.col("owners_ticker").list.len() > 1).height)

s337 = sh.filter(pl.col("cid").is_in(ids))
print("sheet rows for 337:", s337.height)
q = cache(range(2011, 2026))
keys = s337.select("cid", "ticker", "isin").unique()
kq = keys.join(q, on=["ticker", "isin"])
iv = s337.select("cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
kq = kq.with_row_index("r")
hit = kq.join(iv, on=["cid", "ticker", "isin"]).filter(pl.col("date").is_between("primeiro_pregao", "ultimo_pregao"))["r"].unique()
kq = kq.with_columns(pl.col("r").is_in(hit.implode()).alias("inside"))
out = kq.filter(~pl.col("inside"))
print("outside total (all BDI):", out.height, "by company group:",
      out.with_columns(pl.col("cid").is_in(sixty).alias("is60")).group_by("is60", "bdi").len().sort("is60", "bdi"))

mine = out.filter(pl.col("cid").is_in(sixty)).group_by("cid").agg(
    (~pl.col("bdi").is_in(["10", "22"])).sum().alias("my_fora"),
    *[(pl.col("bdi") == b).sum().alias(f"my_{b}") for b in ["02", "05", "06", "07", "08", "58"]],
    (~pl.col("bdi").is_in(["02", "05", "06", "07", "08", "58", "10", "22"])).sum().alias("my_other"),
    pl.col("date").min().alias("my_first"), pl.col("date").max().alias("my_last"))
rep = pl.read_csv(R14 / "reavaliacao_60.csv", try_parse_dates=True)
cmp = rep.select("company_id", "classe", "fora_das_janelas", "bdi_05", "bdi_06", "bdi_07", "bdi_08", "bdi_58", "primeira_fora", "ultima_fora",
                 "diagnostico_round4").join(mine.rename({"cid": "company_id"}), on="company_id", how="left")
bad = cmp.filter((pl.col("fora_das_janelas") != pl.col("my_fora")) | (pl.col("bdi_08") != pl.col("my_08")) | (pl.col("bdi_58") != pl.col("my_58"))
                 | (pl.col("bdi_05") != pl.col("my_05")) | (pl.col("bdi_06") != pl.col("my_06")) | (pl.col("bdi_07") != pl.col("my_07"))
                 | (pl.col("primeira_fora") != pl.col("my_first")) | (pl.col("ultima_fora") != pl.col("my_last")))
print("companies with any mismatch vs reavaliacao_60:", bad.height); print(bad)
print("total my_fora", mine["my_fora"].sum(), "bdi02 outside", mine["my_02"].sum(), "other BDI outside", mine["my_other"].sum())
focus = ["BR_CVM_011215", "BR_CVM_019569", "BR_CVM_027740", "BR_CVM_011312", "BR_CVM_003549", "BR_CVM_020540"]
print(cmp.filter(pl.col("company_id").is_in(focus)))

# diagnostic, independently (unique quotes per candidate company)
d = pl.read_parquet(ROOT / "data/research/round4_audit/cotacoes_classificadas.parquet")
print("diag candidate list lengths", d["candidate_companies"].list.len().value_counts())
dd = d.filter(pl.col("reason") == "data_fora_intervalo").explode("candidate_companies").group_by("candidate_companies").agg(pl.len().alias("diag"))
j = mine.rename({"cid": "company_id"}).join(dd.rename({"candidate_companies": "company_id"}), on="company_id", how="full", coalesce=True)
print("diag vs mine mismatches:", j.filter(pl.col("my_fora").fill_null(0) != pl.col("diag").fill_null(0)).height, "diag companies outside 60:",
      dd.filter(~pl.col("candidate_companies").is_in(sixty)).height)
# exact quote-level comparison for the 60
dq = d.filter(pl.col("reason") == "data_fora_intervalo").explode("candidate_companies").select(
    pl.col("candidate_companies").alias("cid"), "ticker", "isin", pl.col("date").str.slice(0, 10).str.to_date().alias("date"), pl.col("bdi_code").alias("bdi"))
mq = out.filter(pl.col("cid").is_in(sixty) & ~pl.col("bdi").is_in(["10", "22"])).select("cid", "ticker", "isin", "date", "bdi")
print("quote-level: in mine not diag", mq.join(dq, on=["cid", "ticker", "isin", "date", "bdi"], how="anti").height,
      "in diag not mine", dq.join(mq, on=["cid", "ticker", "isin", "date", "bdi"], how="anti").height)
oh = d.filter(pl.col("reason") != "data_fora_intervalo")
print("other diag reason rows:", oh.height, oh.explode("candidate_companies").group_by("candidate_companies", "ticker", "bdi_code").agg(
    pl.len(), pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1")).sort("candidate_companies"))

# ownership of outside quotes (60): any other company owning the (ticker,isin), the isin, or the ticker at that date?
o60 = out.filter(pl.col("cid").is_in(sixty)).select("cid", "ticker", "isin", "date", "bdi")
a = o60.join(own_ti, on=["ticker", "isin"], how="left").join(own_i, on="isin", how="left")
print("outside quotes whose (ticker,isin) owners != {own}:",
      a.filter(pl.col("owners").list.len() != 1).height, " isin owned by other company:",
      a.filter(pl.col("owners_isin").list.len() != 1).height)
other_t = sh.select(pl.col("cid").alias("ocid"), "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
x = o60.join(other_t, on="ticker").filter(pl.col("ocid") != pl.col("cid"))
print("outside quotes whose ticker is also used by another company:", x.select("cid", "ticker", "date").unique().height)
if x.height:
    print(x.group_by("cid", "ocid", "ticker", "isin", "isin_right").agg(pl.len(), pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"),
          pl.col("primeiro_pregao").first(), pl.col("ultimo_pregao").first(),
          pl.col("date").is_between(pl.col("primeiro_pregao"), pl.col("ultimo_pregao")).sum().alias("in_other_interval")))

# quotes never seen by keyed: ticker in the 337's sheet, (ticker,isin) not
tick337 = s337.select("ticker", "cid").unique()
unk = q.join(keys.select("ticker", "isin").unique(), on=["ticker", "isin"], how="anti").join(tick337, on="ticker")
print("cache rows 2011-2025 of 337 tickers with ISIN not in sheet key:", unk.height)
print(unk.with_columns(pl.col("cid").is_in(sixty).alias("is60")).group_by("is60", "cid", "ticker", "isin").agg(
    pl.len(), pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"), pl.col("bdi").unique().sort().str.join(",")).sort("is60", "cid"))
