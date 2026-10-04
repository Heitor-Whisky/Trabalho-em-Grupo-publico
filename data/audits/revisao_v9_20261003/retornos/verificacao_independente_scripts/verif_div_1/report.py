"""Compact per-window report: returns, top gap days with raw evidence, B3 raw events near the day, noise and raw-move test."""
import math
import sys

import polars as pl

from analyze import WINDOWS, cash, stock, noise, window, quotes, yahoo

pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_rows(60); pl.Config.set_fmt_str_lengths(40)
F = lambda v, d=4: "None" if v is None else f"{v:.{d}f}"


def report(cid, fd, tk, k=4):
    out, g, s = window(cid, fd, tk, verbose=False)
    print("=" * 120)
    print(f"{tk} {fd} {out['ysym']} entry {out['entry']} exit {out['exit']} status {out['status']}")
    print(f"  Yahoo ret {out['yahoo_mine']*100:.3f}% (formation {out['yahoo_formation']*100:.3f}%), B3 ret {out['b3']*100:.3f}%, diff {out['diff_pp']:.3f} pp, "
          f"log gap {out['log_gap']*100:.3f}% (sum daily {out['sum_daily']*100:.3f}%), segs {out['seg']}, B3 vol ends {out['vol_ends']}")
    top = g.filter(pl.col("gap").is_not_null()).sort(pl.col("gap").abs(), descending=True).head(k)
    rest = g.filter(pl.col("gap").is_not_null() & ~pl.col("date").is_in(top.head(1)["date"].to_list()))["gap"].abs()
    print(f"  other days |gap|: median {rest.median()*100:.3f}%, p95 {rest.quantile(0.95,'linear')*100:.3f}%, sum others {(g['gap'].sum()-top.head(1)['gap'].sum())*100:.3f}%")
    for r in top.iter_rows(named=True):
        print(f"  -- {r['date']} gap {r['gap']*100:.3f}% | B3 l {F(r['l_b3'])} (x {F(r['x_cal'])}, D {F(r['cash_per_share'])}, ratio {F(r['share_ratio'])}, ev {r['events']}, "
              f"marks '{r['ex_marks']}', dist {r['dist_number']} distchg {r['distribution_changed']}, brk {r['break_reason']}, seg {r['adjustment_segment']}, bar {r['bar']}, vol {r['volume']})")
        print(f"     Yahoo close {F(r['yc'])} adj {F(r['ya'])} vol {r['yv']} | y_raw {F(r['y_raw'])} l_y {F(r['l_y'])} c_y {F(r['c_y'])} s_y {F(r['s_y'])} | "
              f"lvl B3/Yahoo close {F(r['lvl'])} | ibov m {F(r['m'])} | src {r['source_ticker']} raw {r['q_close_raw']} qf {r['quote_factor']} spec '{r['share_spec']}' bdi {r['bdi_code']}")
        if r["bar"]:
            print(f"     series log_gross {F(r['log_gross'])} mine {F(r['my_log_gross'])} m_span {F(r['m_span'])} -> abnormal B3 {F(r['log_gross'] - r['m_span'])}, "
                  f"Yahoo-treatment {F(r['log_gross'] - r['m_span'] - r['gap'])}")
    return out, g, s, top


def raw_events(tk, d0, d1):
    code = tk[:4]
    c = cash.filter((pl.col("code").str.slice(0, 4) == code) & pl.col("com").is_between(d0, d1)).select(
        "code", "typeStock", "corporateAction", "valueCash", "quotedPerShares", "lastDatePriorEx", "dateApproval", "closingPricePriorExDate", "corporateActionPrice", "src")
    st = stock.filter((pl.col("code").str.slice(0, 4) == code) & pl.col("com").is_between(d0, d1)).select("code", "label", "factor", "isinCode", "assetIssued", "lastDatePrior", "approvedOn", "src")
    return c, st


if __name__ == "__main__":
    sel = sys.argv[1:]
    for cid, fd, tk in WINDOWS:
        if tk in sel:
            out, g, s, top = report(cid, fd, tk)
            d = top["date"][0]
            import datetime as dt
            c, st = raw_events(tk, d - dt.timedelta(days=40), d + dt.timedelta(days=5))
            print(c); print(st)
            for excl in ([], top.head(1)["date"].to_list()):
                print("  noise", excl, noise(s, out["exit"], excl))
