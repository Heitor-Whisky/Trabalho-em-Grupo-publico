"""Independent verification of Yahoo x B3 divergences (read-only). Run from repo root."""
import math, sys
import polars as pl

pl.Config.set_tbl_cols(60); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(80)
F = "data/audits/formacao_v9_20261003/resultado_sem_correcoes/"
W = [("BR_CVM_002437", "2012-03-31", "AXIA3"), ("BR_CVM_002437", "2018-12-31", "AXIA3"), ("BR_CVM_018724", "2020-09-30", "BRAP3"),
     ("BR_CVM_025232", "2024-06-30", "CASH3"), ("BR_CVM_002461", "2013-09-30", "CLSC4"), ("BR_CVM_018660", "2025-03-31", "CPFE3"),
     ("BR_CVM_021091", "2021-09-30", "DXCO3"), ("BR_CVM_019615", "2025-09-30", "GRND3"), ("BR_CVM_021067", "2025-09-30", "MDNE3"),
     ("BR_CVM_023507", "2024-09-30", "OFSA3"), ("BR_CVM_020257", "2014-06-30", "TAEE11"), ("BR_CVM_020028", "2025-09-30", "VLID3"),
     ("BR_CVM_007811", "2026-06-30", "JFEN3")]
sel = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else range(len(W))
cal = pl.read_parquet(F + "calendario.parquet").select("date").sort("date")
ret = pl.read_parquet(F + "retornos_formacao.parquet")
ibov = pl.read_parquet("data/research/precos_yahoo_20261003/precos.parquet").filter(pl.col("provider_symbol") == "^BVSP").select(
    "date", pl.col("open").alias("ib_open"), pl.col("adjusted_close").alias("ibov")).sort("date")
SER = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
COLS = ["provider_symbol", "date", "source_ticker", "close", "close_raw", "adjusted_close", "volume", "cash_per_share", "share_ratio",
        "events", "ex_marks", "dist_number", "distribution_changed", "break_reason", "adjustment_segment", "log_gross"]
QT = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]

for i in sel:
    cid, fd, tk = W[i]
    r = ret.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == pl.lit(fd).str.to_date())).row(0, named=True)
    sym, b3 = r["provider_symbol"], tk + ".B3"
    entry, exit_ = r["entry"], r["exit"]
    y = pl.read_parquet("data/research/precos_yahoo_20261003/precos.parquet").filter(pl.col("provider_symbol") == sym).select(
        "date", pl.col("open").alias("y_open"), pl.col("close").alias("y_close"), pl.col("adjusted_close").alias("y_adj"), pl.col("volume").alias("y_vol")).sort("date")
    s = pl.concat([pl.read_parquet(p, columns=COLS).filter(pl.col("provider_symbol") == b3) for p in SER]).sort("date")
    q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "bdi_code", "open", "high", "low", "close_raw", "quote_factor", "share_spec",
                                                  "trades_count", "quantity", "dist_number"]).filter(pl.col("ticker").is_in(s["source_ticker"].unique().to_list()))
                   for p in QT]).with_columns(pl.col("date").str.to_date()).unique(["ticker", "date", "bdi_code"]).sort("date")
    # Yahoo return
    ye = y.filter(pl.col("date") <= entry).tail(1).row(0, named=True); yx = y.filter(pl.col("date") <= exit_).tail(1).row(0, named=True)
    y_ret = yx["y_adj"] / ye["y_adj"] - 1
    # B3 return: as-of backward on the calendar
    se = s.filter(pl.col("date") <= entry).tail(1).row(0, named=True); sx = s.filter(pl.col("date") <= exit_).tail(1).row(0, named=True)
    b_ret = sx["adjusted_close"] / se["adjusted_close"] - 1
    print("=" * 160)
    print(f"[{i}] {tk} {fd} {sym} entry {entry} exit {exit_} | Yahoo {y_ret:.6f} (formation {r['return_yahoo_adj']:.6f}) | B3 {b_ret:.6f} "
          f"seg {se['adjustment_segment']}->{sx['adjustment_segment']} entry bar {se['date']} vol {se['volume']} exit bar {sx['date']} vol {sx['volume']} "
          f"| diff {100 * (b_ret - y_ret):.3f} pp | log gap {math.log1p(b_ret) - math.log1p(y_ret):.5f}")
    # Daily decomposition on calendar days
    d = cal.filter(pl.col("date").is_between(entry, exit_)).join(s, on="date", how="left").join(y, on="date", how="left").join(ibov, on="date", how="left").sort("date")
    d = d.with_columns(pl.col("close").is_not_null().alias("b3_bar"), pl.col("y_close").is_not_null().alias("y_bar"))
    d = d.with_columns([pl.col(c).forward_fill() for c in ["adjusted_close", "close", "y_close", "y_adj", "ibov", "adjustment_segment"]])
    d = d.with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("l_b3"),
                       (pl.col("y_adj") / pl.col("y_adj").shift(1)).log().alias("l_y"),
                       (pl.col("y_close") / pl.col("y_close").shift(1)).log().alias("ly_raw"),
                       (pl.col("close") / pl.col("close").shift(1)).log().alias("lb_raw"),
                       (pl.col("ibov") / pl.col("ibov").shift(1)).log().alias("m")).with_columns((pl.col("l_b3") - pl.col("l_y")).alias("gap"))
    print("sum daily gap", d["gap"].sum())
    top = d.filter(pl.col("gap").abs() > 0.004).select("date", "b3_bar", "y_bar", "close", "y_close", "lb_raw", "ly_raw", "l_b3", "l_y", "gap", "m", "cash_per_share",
                                                       "share_ratio", "events", "ex_marks", "dist_number", "break_reason", "adjustment_segment", "y_vol", "volume")
    print(top)
    # Context around biggest gap day(s)
    for day in top.sort(pl.col("gap").abs(), descending=True).head(3)["date"].to_list():
        lo, hi = cal.filter(pl.col("date") < day).tail(4)["date"][0], cal.filter(pl.col("date") > day).head(3)["date"][-1]
        print(f"--- context {day}")
        ctx = cal.filter(pl.col("date").is_between(lo, hi)).join(q.rename({"dist_number": "q_dist"}), on="date", how="left").join(
            y, on="date", how="left").join(ibov, on="date", how="left").join(s.select("date", "close", "adjusted_close", "cash_per_share", "share_ratio", "events"), on="date", how="left")
        ctx = ctx.with_columns((pl.col("y_adj") / pl.col("y_close")).alias("y_adjfac"))
        print(ctx.select("date", "ticker", "bdi_code", "open", "high", "low", "close_raw", "quote_factor", "share_spec", "q_dist", "trades_count", "quantity",
                         "y_open", "y_close", "y_adj", "y_adjfac", "y_vol", "ib_open", "ibov", "close", "adjusted_close", "cash_per_share", "share_ratio", "events"))
