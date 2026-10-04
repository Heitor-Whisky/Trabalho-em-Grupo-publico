"""Independent verifier: recompute Yahoo and B3 window returns, daily gap decomposition, raw COTAHIST, B3 events, noise."""
import math
import sys
from datetime import timedelta

import polars as pl

pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(260); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(60)
R = "data/"
YAHOO = R + "research/precos_yahoo_20261003/precos.parquet"
SER = [R + "research/serie_b3_20261002/series_b3.parquet", R + "research/serie_b3_recuperadas_20261003/series_b3.parquet"]
COT = [R + "research/cotahist_b3_20261002/cotacoes.parquet", R + "research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
EV = [R + "research/eventos_b3_20261002", R + "research/eventos_b3_recuperadas_20261003"]
FORM = R + "audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet"

W = {"ABEV3": ("BR_CVM_023264", "2014-12-31"), "AXIA3": ("BR_CVM_002437", "2013-09-30"), "BLAU3": ("BR_CVM_024627", "2025-09-30"),
     "BRKM5": ("BR_CVM_004820", "2018-03-31"), "CGAS5": ("BR_CVM_015636", "2019-09-30"), "CMIG3": ("BR_CVM_002453", "2012-09-30"),
     "CSNA3": ("BR_CVM_004030", "2013-09-30"), "EALT4": ("BR_CVM_005380", "2021-12-31"), "HBRE3": ("BR_CVM_025402", "2025-09-30"),
     "MEAL3": ("BR_CVM_023574", "2018-12-31"), "SBSP3": ("BR_CVM_014443", "2011-12-31"), "TIMS3": ("BR_CVM_024929", "2023-03-31"),
     "AMBP3": ("BR_CVM_024961", "2023-09-30"), "LUPA3": ("BR_CVM_020060", "2011-09-30")}


def run(ticker, ntop=4):
    cid, fd = W[ticker]
    f = pl.read_parquet(FORM).filter((pl.col("company_id") == cid) & (pl.col("formation_date") == pl.lit(fd).str.to_date())).row(0, named=True)
    entry, exit_ = f["entry"], f["exit"]
    ysym, bsym = f["provider_symbol"], ticker + ".B3"
    lo = entry - timedelta(days=420)
    y = pl.scan_parquet(YAHOO).filter((pl.col("provider_symbol") == ysym) & pl.col("date").is_between(lo, exit_ + timedelta(days=10))).select(
        "date", pl.col("close").alias("yc"), pl.col("adjusted_close").alias("ya"), pl.col("volume").alias("yv")).collect().sort("date")
    ib = pl.scan_parquet(YAHOO).filter((pl.col("provider_symbol") == "^BVSP") & pl.col("date").is_between(lo, exit_ + timedelta(days=10))).select(
        "date", pl.col("adjusted_close").alias("ib")).collect().drop_nulls().sort("date")
    cols = ["date", "close", "close_raw", "volume", "adjusted_close", "cash_per_share", "share_ratio", "events", "ex_marks", "dist_number",
            "distribution_changed", "break_reason", "adjustment_segment", "source_ticker", "price_source"]
    b = pl.concat([pl.scan_parquet(p).filter((pl.col("provider_symbol") == bsym) & pl.col("date").is_between(lo, exit_ + timedelta(days=10))).select(cols).collect()
                   for p in SER]).sort("date")
    # Yahoo return
    ye = y.filter(pl.col("date") == entry).row(0, named=True); yx = y.filter(pl.col("date") == exit_).row(0, named=True)
    ry = yx["ya"] / ye["ya"] - 1
    # B3 return, as-of backward on entry/exit
    be = b.filter(pl.col("date") <= entry).tail(1).row(0, named=True); bx = b.filter(pl.col("date") <= exit_).tail(1).row(0, named=True)
    rb = bx["adjusted_close"] / be["adjusted_close"] - 1
    print(f"===== {ticker} {fd} {cid} entry {entry} exit {exit_} status {f['return_status']}")
    print(f"Yahoo: adj {ye['ya']:.6f} -> {yx['ya']:.6f} (form {f['entry_adjusted']:.6f} -> {f['exit_adjusted']:.6f}); return {ry*100:.3f}% (form {f['return_yahoo_adj']*100:.3f}%)")
    print(f"B3: bar {be['date']} adj {be['adjusted_close']:.6f} seg {be['adjustment_segment']} vol {be['volume'] if be['date']==entry else 0} -> bar {bx['date']} adj {bx['adjusted_close']:.6f} seg {bx['adjustment_segment']} vol {bx['volume'] if bx['date']==exit_ else 0}; return {rb*100:.3f}%")
    print(f"diff pp {(rb-ry)*100:.3f}; log gap {(math.log1p(rb)-math.log1p(ry))*100:.3f}%")
    # daily merge in window
    d = b.join(y, on="date", how="full", coalesce=True).sort("date").join(ib, on="date", how="left")
    d = d.with_columns(pl.col("ya", "yc", "ib").forward_fill(), pl.col("adjusted_close").forward_fill().alias("ba"),
                       pl.col("close").forward_fill().alias("pc"))
    d = d.filter(pl.col("date").is_between(entry, exit_)).with_columns(
        (pl.col("ba") / pl.col("ba").shift(1)).log().alias("lb"), (pl.col("ya") / pl.col("ya").shift(1)).log().alias("ly"),
        (pl.col("yc") / pl.col("yc").shift(1)).log().alias("yraw"), (pl.col("pc") / pl.col("pc").shift(1)).log().alias("xraw"),
        (pl.col("ib") / pl.col("ib").shift(1)).log().alias("m"))
    d = d.with_columns((pl.col("lb") - pl.col("ly")).alias("gap"), (pl.col("ly") - pl.col("yraw")).alias("cy"),
                       (pl.col("pc") / pl.col("yc")).alias("lvl")).slice(1)
    print("sum daily gap", round(float(d["gap"].sum()) * 100, 3))
    top = d.sort(pl.col("gap").abs(), descending=True).head(ntop)
    print(top.select("date", "gap", "lb", "ly", "xraw", "yraw", "cy", "m", "cash_per_share", "share_ratio", "events", "ex_marks", "close", "yc", "volume", "yv", "lvl"))
    return dict(f=f, y=y, b=b, ib=ib, d=d, entry=entry, exit=exit_, top=top)


def around(ticker, day, k=3):
    cid, fd = W[ticker]
    day = pl.lit(day).str.to_date() if isinstance(day, str) else day
    r = run.__globals__  # noqa
    q = pl.concat([pl.scan_parquet(p).filter(pl.col("ticker") == ticker).select("date", "bdi_code", "ticker", "share_spec", "close_raw", "quote_factor",
                                                                                "dist_number", "quantity", "volume", "trades_count", "isin", "open", "high", "low").collect() for p in COT]).unique().with_columns(pl.col("date").str.to_date()).sort("date")
    return q


def events(code, d0, d1):
    out = []
    for e in EV:
        c = pl.read_parquet(e + "/eventos_dinheiro.parquet").filter(pl.col("code") == code).with_columns(
            pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("com"))
        c = c.filter(pl.col("com").is_between(pl.lit(d0).str.to_date(), pl.lit(d1).str.to_date()))
        out.append(c.select("com", "typeStock", "corporateAction", "valueCash", "quotedPerShares", "dateApproval", "closingPricePriorExDate", "corporateActionPrice", "ratio"))
        s = pl.read_parquet(e + "/eventos_acoes.parquet").filter(pl.col("code") == code)
        s = s.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("com")).filter(
            pl.col("com").is_between(pl.lit(d0).str.to_date(), pl.lit(d1).str.to_date()))
        if s.height:
            print("STOCK", e, s)
    print(pl.concat(out).unique().sort("com"))


if __name__ == "__main__":
    run(sys.argv[1])
