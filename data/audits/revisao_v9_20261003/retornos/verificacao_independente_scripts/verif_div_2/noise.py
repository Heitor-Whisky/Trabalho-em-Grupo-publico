"""Independent noise and raw-move tests on the attributed days (read-only). Run from repo root."""
import math
import numpy as np
import polars as pl

F = "data/audits/formacao_v9_20261003/resultado_sem_correcoes/"
SER = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
QT = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
# (ticker, b3 symbol, exit, day, B3 cash per share on the day, Yahoo implied cash fraction of prev close, B3 ratio, Yahoo ratio)
# Treatments are given as the ex-reference price multiplier on the previous close: B3 ref = (P - D_b3) / r_b3 ; Yahoo ref = P*(1-f_y)/r_y
CASES = [
    ("AXIA3 2012", "AXIA3.B3", "2012-07-02", "2012-05-21"),
    ("AXIA3 2018", "AXIA3.B3", "2019-04-01", "2019-01-03"),
    ("BRAP3 2020", "BRAP3.B3", "2021-01-04", "2020-11-12"),
    ("CASH3 2024", "CASH3.B3", "2024-09-30", "2024-09-03"),
    ("CLSC4 2013", "CLSC4.B3", "2014-01-02", "2014-01-02"),
    ("CPFE3 2025", "CPFE3.B3", "2025-06-30", "2025-04-30"),
    ("DXCO3 2021", "DXCO3.B3", "2022-01-03", "2021-12-15"),
    ("GRND3 2025", "GRND3.B3", "2026-01-02", "2025-12-29"),
    ("MDNE3 2025", "MDNE3.B3", "2026-01-02", "2026-01-02"),
    ("OFSA3 2024", "OFSA3.B3", "2025-01-02", "2025-01-02"),
    ("TAEE11 2014", "TAEE11.B3", "2014-09-30", "2014-09-29"),
    ("TAEE11 2014 (26/09)", "TAEE11.B3", "2014-09-30", "2014-09-26"),
    ("VLID3 2025", "VLID3.B3", "2026-01-02", "2025-12-01"),
    ("JFEN3 2026", "JFEN3.B3", "2026-09-30", "2026-09-18"),
]
cal = pl.read_parquet(F + "calendario.parquet").select("date").sort("date")
ib = pl.read_parquet("data/research/precos_yahoo_20261003/precos.parquet").filter(pl.col("provider_symbol") == "^BVSP").select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")
yah = pl.read_parquet("data/research/precos_yahoo_20261003/precos.parquet", columns=["provider_symbol", "date", "close", "adjusted_close"])
q_all = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "bdi_code", "open", "close_raw", "quote_factor"]) for p in QT]).with_columns(pl.col("date").str.to_date()).unique(["ticker", "date", "bdi_code"])
for name, sym, exit_, day in CASES:
    exit_, day = pl.lit(exit_).str.to_date(), pl.lit(day).str.to_date()
    s = pl.concat([pl.read_parquet(p).filter(pl.col("provider_symbol") == sym) for p in SER], how="diagonal").sort("date")
    s = s.join(q_all.rename({"ticker": "source_ticker", "close_raw": "q_close_raw"}).drop("bdi_code"), on=["source_ticker", "date"], how="left")
    s = s.with_columns((pl.col("open") / pl.col("quote_factor")).alias("open_ps"), pl.col("date").shift(1).alias("prev_date"), pl.col("close").shift(1).alias("prev_close"),
                       (pl.col("source_ticker") != pl.col("source_ticker").shift(1)).fill_null(False).alias("junction"))
    s = s.join_asof(ib.rename({"ibov": "ib1"}), on="date", strategy="backward").sort("prev_date").join_asof(
        ib.rename({"date": "prev_date", "ibov": "ib0"}), on="prev_date", strategy="backward").sort("date")
    s = s.with_columns((pl.col("ib1") / pl.col("ib0")).log().alias("m"), (pl.col("open_ps") / pl.col("prev_close")).log().alias("gap_open"))
    d = s.filter(pl.col("date") == day).row(0, named=True)
    days = cal.filter(pl.col("date") <= exit_).tail(250)
    clean = s.filter(pl.col("date").is_between(days["date"][0], days["date"][-1]) & (pl.col("volume") > 0) & pl.col("events").is_null() & pl.col("break_reason").is_null()
                     & ~pl.col("junction") & ~(pl.col("distribution_changed").fill_null(False) & (pl.col("ex_marks").fill_null("") != "")) & (pl.col("date") != day)
                     & pl.col("m").is_not_null() & pl.col("log_gross").is_not_null())
    x, mm, g = clean["log_gross"].to_numpy(), clean["m"].to_numpy(), clean["gap_open"].drop_nulls().to_numpy()
    beta = float(np.cov(x, mm)[0, 1] / np.var(mm, ddof=1))
    a1, ab = np.abs(x - mm), np.abs(x - beta * mm)
    p = lambda v, q: float(np.quantile(v, q))
    # Yahoo implied treatment on the day: Yahoo log return minus COTAHIST raw log move
    ysym = sym.replace(".B3", ".SA")
    y = yah.filter(pl.col("provider_symbol") == ysym).sort("date").with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("ly"),
                                                                                  (pl.col("close") / pl.col("close").shift(1)).log().alias("ly_raw"), pl.col("date").shift(1).alias("ypd"))
    yr = y.filter(pl.col("date") == day).row(0, named=True)
    raw = math.log(d["close"] / d["prev_close"])
    lb3 = d["log_gross"]
    # Yahoo's total log on the day relative to the official prior close (if Yahoo's prior bar is the same day as B3 prior bar)
    t_b3 = lb3 - raw  # B3 treatment (log): ln r - ln(1 - D/P)
    t_y = yr["ly"] - raw  # Yahoo treatment relative to official raw move (includes bar error if any)
    e_b3, e_y = lb3 - d["m"], yr["ly"] - d["m"]
    eb_b3, eb_y = lb3 - beta * d["m"], yr["ly"] - beta * d["m"]
    go = d["gap_open"]
    print(f"{name:22s} day {d['date']} prev {d['prev_date']} P0 {d['prev_close']:.4f} open {d['open_ps']:.4f} close {d['close']:.4f} raw {raw*100:+.2f}% m {d['m']*100:+.2f}% "
          f"| treat B3 {t_b3*100:+.2f} Y {t_y*100:+.2f} | close abn(b=1) B3 {e_b3*100:+.2f} Y {e_y*100:+.2f} p95 {p(a1,.95)*100:.2f} p99 {p(a1,.99)*100:.2f} n {len(a1)} "
          f"| beta {beta:.2f} abn B3 {eb_b3*100:+.2f} Y {eb_y*100:+.2f} p95 {p(ab,.95)*100:.2f} p99 {p(ab,.99)*100:.2f} "
          f"| open gap B3 {(go + t_b3)*100:+.2f} Y {(go + t_y)*100:+.2f} gap noise p95 {p(np.abs(g),.95)*100:.2f} p99 {p(np.abs(g),.99)*100:.2f} med {float(np.median(np.abs(g)))*100:.2f} | y prev {yr['ypd']}")
