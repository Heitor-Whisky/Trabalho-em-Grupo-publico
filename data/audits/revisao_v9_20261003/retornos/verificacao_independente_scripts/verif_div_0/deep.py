"""Deep dive for one window: noise, raw COTAHIST rows, B3 events and Yahoo bars around the key days."""
import math
import sys
from datetime import timedelta

import polars as pl

sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
from verif import COT, EV, run  # noqa: E402

CAL = "data/audits/formacao_v9_20261003/resultado_sem_correcoes/calendario.parquet"


def noise(o):
    b, ib, exit_ = o["b"], o["ib"], o["exit"]
    cal = pl.read_parquet(CAL).select("date").sort("date").filter(pl.col("date") <= exit_).tail(250)
    start = cal["date"][0]
    bb = b.filter(pl.col("volume") > 0).sort("date").with_columns(pl.col("date").shift(1).alias("pd"), pl.col("adjusted_close").shift(1).alias("pa"))
    ibs = ib.sort("date")
    bb = bb.join_asof(ibs.rename({"date": "d1", "ib": "i1"}), left_on="date", right_on="d1", strategy="backward")
    bb = bb.sort("pd").join_asof(ibs.rename({"date": "d0", "ib": "i0"}), left_on="pd", right_on="d0", strategy="backward").sort("date")
    bb = bb.with_columns((pl.col("adjusted_close") / pl.col("pa")).log().alias("r"), (pl.col("i1") / pl.col("i0")).log().alias("m"))
    clean = bb.filter(pl.col("date").is_between(start, exit_) & pl.col("events").is_null() & pl.col("break_reason").is_null()
                      & ~(pl.col("distribution_changed").fill_null(False) & (pl.col("ex_marks").fill_null("") != "")) & pl.col("r").is_not_null())
    a = (clean["r"] - clean["m"]).abs()
    # beta by OLS on the clean days
    x, y = clean["m"].to_numpy(), clean["r"].to_numpy()
    xm, ym = x.mean(), y.mean()
    beta = float(((x - xm) * (y - ym)).sum() / ((x - xm) ** 2).sum())
    resid = abs(y - ym - beta * (x - xm))
    import numpy as np
    out = dict(n=a.len(), p95=float(a.quantile(0.95, "linear")), p99=float(a.quantile(0.99, "linear")), beta=beta,
               p95b=float(np.quantile(resid, 0.95)), p99b=float(np.quantile(resid, 0.99)), alpha=ym - beta * xm)
    return out, bb


def show(ticker, days, ev_from=None, ev_to=None, code=None, cot_tickers=None, pad=6):
    o = run(ticker, ntop=6)
    nz, bb = noise(o)
    print(f"NOISE n={nz['n']} p95={nz['p95']*100:.2f}% p99={nz['p99']*100:.2f}% beta={nz['beta']:.2f} beta-resid p95={nz['p95b']*100:.2f}% p99={nz['p99b']*100:.2f}%")
    d = o["d"]
    for day in days:
        dd = pl.lit(day).str.to_date()
        row = d.filter(pl.col("date") == dd)
        if row.height:
            r = row.row(0, named=True)
            bar = bb.filter(pl.col("date") == dd)
            m_span = bar["m"][0] if bar.height else r["m"]
            eb = r["lb"] - m_span
            ey = r["ly"] - m_span
            ebb = r["lb"] - nz["beta"] * m_span
            eyb = r["ly"] - nz["beta"] * m_span
            print(f"DAY {day}: lb {r['lb']*100:.2f}% ly {r['ly']*100:.2f}% xraw {r['xraw']*100:.2f}% yraw {r['yraw']*100:.2f}% m(span) {m_span*100:.2f}% | abn B3 {eb*100:.2f}% abn Y(full day) {ey*100:.2f}% | beta-adj B3 {ebb*100:.2f}% Y {eyb*100:.2f}%")
    tk = cot_tickers or [ticker]
    lo = min(pl.Series([days[0]]).str.to_date()) - timedelta(days=pad + 4)
    hi = max(pl.Series([days[-1]]).str.to_date()) + timedelta(days=pad)
    q = pl.concat([pl.scan_parquet(p).filter(pl.col("ticker").is_in(tk)).select(
        "date", "bdi_code", "ticker", "share_spec", "close_raw", "quote_factor", "dist_number", "quantity", "trades_count", "isin").collect() for p in COT]).unique()
    q = q.with_columns(pl.col("date").str.to_date()).filter(pl.col("date").is_between(lo, hi)).sort("ticker", "date")
    print("COTAHIST"); print(q)
    y = o["y"].filter(pl.col("date").is_between(lo, hi))
    print("YAHOO"); print(y.with_columns((pl.col("ya") / pl.col("yc")).alias("adj_ratio")))
    code = code or ticker[:4]
    e0 = pl.lit(ev_from).str.to_date() if ev_from else lo - timedelta(days=30)
    e1 = pl.lit(ev_to).str.to_date() if ev_to else hi
    for e in EV:
        c = pl.read_parquet(e + "/eventos_dinheiro.parquet").filter(pl.col("code") == code).with_columns(
            pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("com"))
        c = c.filter(pl.col("com").is_between(e0, e1))
        if c.height:
            print("CASH", e); print(c.select("com", "typeStock", "corporateAction", "valueCash", "quotedPerShares", "dateApproval", "closingPricePriorExDate", "corporateActionPrice", "ratio").sort("com"))
        s = pl.read_parquet(e + "/eventos_acoes.parquet").filter(pl.col("code") == code)
        s = s.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("com")).filter(pl.col("com").is_between(e0 - timedelta(days=200), e1 + timedelta(days=200)))
        if s.height:
            print("STOCK", e); print(s)
    return o, nz, bb


if __name__ == "__main__":
    t = sys.argv[1]
    days = sys.argv[2].split(",")
    kw = {}
    for a in sys.argv[3:]:
        k, v = a.split("=")
        kw[k] = v.split("+") if k == "cot_tickers" else v
    show(t, days, **kw)
