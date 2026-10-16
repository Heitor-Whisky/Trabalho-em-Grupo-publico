"""Independent recomputation of Yahoo and B3 window returns and daily decomposition for the 14 windows."""
import datetime as dt
import math
import sys
from pathlib import Path

import polars as pl

pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(60)
ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
D = Path(__file__).resolve().parent
from extract_list import WINDOWS  # noqa

ret = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet",
                      columns=["company_id", "formation_date", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "return_yahoo_adj", "return_status"])
cal = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/calendario.parquet").select("date").sort("date")
ser = pl.read_parquet(D / "ser.parquet"); quotes = pl.read_parquet(D / "quotes.parquet"); yahoo = pl.read_parquet(D / "yahoo.parquet")
cash = pl.read_parquet(D / "cash.parquet"); stock = pl.read_parquet(D / "stock.parquet")
ibov = yahoo.filter(pl.col("provider_symbol") == "^BVSP").select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")


def num(c):
    return pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)


def window(cid, fd, tk, verbose=True):
    w = ret.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == dt.date.fromisoformat(fd))).row(0, named=True)
    entry, exit_, ysym = w["entry"], w["exit"], w["provider_symbol"]
    s = ser.filter(pl.col("provider_symbol") == tk + ".B3").sort("date")
    s = s.join(quotes.rename({"ticker": "source_ticker", "close_raw": "q_close_raw", "dist_number": "q_dist", "volume": "q_fin", "quantity": "q_qty"}),
               on=["source_ticker", "date"], how="left")
    s = s.with_columns(pl.col("date").shift(1).alias("pdate"), pl.col("close").shift(1).alias("pclose"), (pl.col("close_raw") / pl.col("close")).alias("qf_impl"))
    # Market log return over the same span as each bar (previous bar date -> bar date), as-of backward.
    s = s.sort("date").join_asof(ibov.rename({"date": "_d1", "ibov": "i1"}), left_on="date", right_on="_d1", strategy="backward")
    s = s.sort("pdate").join_asof(ibov.rename({"date": "_d0", "ibov": "i0"}), left_on="pdate", right_on="_d0", strategy="backward").sort("date")
    s = s.with_columns((pl.col("i1") / pl.col("i0")).log().alias("m_span"))
    s = s.with_columns((pl.col("close") / pl.col("pclose")).log().alias("x"),
                       (pl.col("close") * pl.col("share_ratio") / (pl.col("pclose") - pl.col("cash_per_share"))).log().alias("my_log_gross"))
    days = cal.filter(pl.col("date").is_between(entry, exit_))
    g = days.join(s, on="date", how="left").sort("date").with_columns(pl.col("close").is_not_null().alias("bar"))
    g = g.with_columns([pl.col(c).forward_fill() for c in ["adjusted_close", "adjustment_segment", "close"]])
    y = yahoo.filter(pl.col("provider_symbol") == ysym).select("date", pl.col("close").alias("yc"), pl.col("adjusted_close").alias("ya"), pl.col("volume").alias("yv"))
    g = g.join(y, on="date", how="left").join(ibov, on="date", how="left").sort("date").with_columns(
        pl.col("yc").forward_fill(), pl.col("ya").forward_fill(), pl.col("ibov").forward_fill())
    g = g.with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("l_b3"),
                       (pl.col("ya") / pl.col("ya").shift(1)).log().alias("l_y"), (pl.col("yc") / pl.col("yc").shift(1)).log().alias("y_raw"),
                       (pl.col("close") / pl.col("close").shift(1)).log().alias("x_cal"), (pl.col("ibov") / pl.col("ibov").shift(1)).log().alias("m"))
    g = g.with_columns((pl.col("l_y") - pl.col("y_raw")).alias("c_y"), (pl.col("y_raw") - pl.col("x_cal")).alias("s_y"),
                       (pl.col("l_b3") - pl.col("l_y")).alias("gap"), (pl.col("close") / pl.col("yc")).alias("lvl"))
    yr = w["exit_adjusted"] / w["entry_adjusted"] - 1
    e0, e1 = g.filter(pl.col("date") == entry).row(0, named=True), g.filter(pl.col("date") == exit_).row(0, named=True)
    b3r = e1["adjusted_close"] / e0["adjusted_close"] - 1
    seg_ok = e0["adjustment_segment"] == e1["adjustment_segment"]
    total = math.log1p(b3r) - math.log1p(yr)
    out = dict(cid=cid, fd=fd, tk=tk, ysym=ysym, entry=entry, exit=exit_, status=w["return_status"], yahoo_formation=w["return_yahoo_adj"], yahoo_mine=yr,
               b3=b3r, diff_pp=(b3r - yr) * 100, log_gap=total, sum_daily=g["gap"].sum(), seg=(e0["adjustment_segment"], e1["adjustment_segment"]),
               vol_ends=(e0["volume"] if e0["bar"] else 0, e1["volume"] if e1["bar"] else 0))
    if verbose:
        print("=" * 160); print(out)
        top = g.filter(pl.col("gap").abs() > 0.004).select("date", "source_ticker", "bar", "q_close_raw", "quote_factor", "close", "volume", "cash_per_share", "share_ratio",
                                                          "events", "ex_marks", "dist_number", "break_reason", "adjustment_segment", "share_spec", "bdi_code",
                                                          "yc", "ya", "yv", "x_cal", "y_raw", "l_b3", "l_y", "c_y", "s_y", "gap", "lvl", "m", "log_gross", "my_log_gross", "m_span")
        print(top)
    return out, g, s


def noise(s, end, exclude=(), n=250):
    days = cal.filter(pl.col("date") <= end).tail(n)
    b = s.filter(pl.col("date").is_between(days["date"][0], end) & (pl.col("volume") > 0) & pl.col("events").is_null() & pl.col("break_reason").is_null()
                 & (pl.col("cash_per_share") == 0) & (pl.col("share_ratio") == 1) & ~pl.col("date").is_in(list(exclude))
                 & ~(pl.col("distribution_changed").fill_null(False) & (pl.col("ex_marks").fill_null("") != ""))
                 & (pl.col("source_ticker") == pl.col("source_ticker").shift(1)).fill_null(False))
    a = (b["log_gross"] - b["m_span"]).abs().drop_nulls()
    return dict(p95=a.quantile(0.95, "linear"), p99=a.quantile(0.99, "linear"), n=a.len(), p50=a.median())


if __name__ == "__main__":
    sel = sys.argv[1:] or [t for _, _, t in WINDOWS]
    for cid, fd, tk in WINDOWS:
        if tk in sel:
            window(cid, fd, tk)
