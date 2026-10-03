"""Valida as séries de retorno total da B3 contra o fechamento ajustado do Yahoo, nos papéis com as duas fontes.

Executar da raiz, depois de construir.py: python data/research/serie_b3_20261002/validar.py
1. Janelas da base v7 (data/audits/formacao_v7_20261002/resultado): para cada linha com retorno observado
   no Yahoo, o retorno da série B3 do mesmo ticker nas mesmas datas de entrada e saída.
2. Janelas trimestrais de todos os pares (ticker com Yahoo e B3), no calendário da v7.
4. Quebras por evento não registrado (marca ex sem evento): o retorno diário bruto da B3 (sem o evento)
   contra o do Yahoo no mesmo pregão; uma divergência grande confirma que havia um evento a ajustar.
3. Liquidez: presença e decisão de liquidez (marketdata.services.formation_panel.yahoo_liquidity) medidas nas
   duas fontes para os mesmos candidatos e datas.
Saídas: validacao_janelas_v7.parquet, validacao_janelas_todas.parquet, validacao_liquidez.parquet,
maiores_diferencas.csv e validacao.json.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import fill_calendar
from marketdata.services.formation_panel import formation_dates, load_candidates, yahoo_liquidity

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V7 = ROOT / "data/audits/formacao_v7_20261002"
YAHOO = ROOT / "data/research/precos_yahoo_20261002/v6/precos.parquet"
BANDS = [0.001, 0.005, 0.01, 0.02, 0.05]


def window_returns(prices, frame, entry="entry", exit="exit"):
    bars = prices.select("provider_symbol", "date", "adjusted_close", "volume")
    for end in [entry, exit]:
        frame = frame.join(bars.rename({"date": end, "adjusted_close": end + "_adj", "volume": end + "_vol"}), on=["provider_symbol", end], how="left")
    ok = (pl.col(entry + "_adj") > 0) & (pl.col(exit + "_adj") > 0) & (pl.col(entry + "_vol") > 0) & (pl.col(exit + "_vol") > 0)
    if "adjustment_segment" in prices.columns:
        seg = prices.select("provider_symbol", "date", "adjustment_segment")
        for end in [entry, exit]:
            frame = frame.join(seg.rename({"date": end, "adjustment_segment": end + "_seg"}), on=["provider_symbol", end], how="left")
        ok = ok & (pl.col(entry + "_seg") == pl.col(exit + "_seg"))
    return frame.with_columns(pl.when(ok.fill_null(False)).then(pl.col(exit + "_adj") / pl.col(entry + "_adj") - 1).alias("ret"))


def summary(diff):
    d = diff.drop_nulls()
    out = {"n": d.len(), "median_abs": float(d.abs().median()) if d.len() else None, "mean": float(d.mean()) if d.len() else None}
    out |= {f"share_abs_le_{b}": float((d.abs() <= b).mean()) if d.len() else None for b in BANDS}
    return out


def main():
    calendar = pl.read_parquet(V7 / "resultado/calendario.parquet")
    series = pl.read_parquet(O / "series_b3.parquet")
    outside = series.join(calendar.select("date"), on="date", how="anti")
    b3 = fill_calendar(series, calendar, outside="drop")
    yahoo = pl.read_parquet(YAHOO)
    candidates = load_candidates(V7 / "../formacao_v6_20261002/candidatos/candidatos.csv")
    pairs = candidates.select("ticker", "provider_symbol").unique().with_columns((pl.col("ticker") + ".B3").alias("b3_symbol")).filter(
        pl.col("provider_symbol").is_in(yahoo["provider_symbol"].unique().to_list()))
    # 1. Windows of the v7 base.
    v7 = pl.read_parquet(V7 / "resultado/painel_formacao.parquet").filter(pl.col("return_status_3m") == "observed").select(
        "company_id", "formation_date", "ticker", "provider_symbol", pl.col("entry_3m").alias("entry"), pl.col("exit_3m").alias("exit"),
        pl.col("return_yahoo_adj_3m").alias("ret_yahoo"))
    w = window_returns(b3, v7.with_columns((pl.col("ticker") + ".B3").alias("provider_symbol")).drop("ret_yahoo")).select(
        "company_id", "formation_date", pl.col("ret").alias("ret_b3"), "entry_seg", "exit_seg")
    w = v7.join(w, on=["company_id", "formation_date"], how="left").with_columns((pl.col("ret_b3") - pl.col("ret_yahoo")).alias("diff"))
    w.write_parquet(O / "validacao_janelas_v7.parquet")
    # 2. All quarterly windows of all pairs.
    dates = formation_dates(date(2010, 3, 31), date(2026, 6, 30))
    days = calendar.select("date").sort("date")
    grid = pl.DataFrame({"formation_date": dates[:-1], "next": dates[1:]}).with_columns(
        (pl.col("formation_date") + pl.duration(days=1)).alias("_a")).sort("_a").join_asof(days.rename({"date": "entry"}), left_on="_a", right_on="entry", strategy="forward").sort("next").join_asof(
        days.rename({"date": "exit"}), left_on="next", right_on="exit", strategy="forward").drop("_a").drop_nulls()
    allw = pairs.join(grid, how="cross")
    ry = window_returns(yahoo, allw).select("ticker", "formation_date", pl.col("ret").alias("ret_yahoo"))
    rb = window_returns(b3, allw.drop("provider_symbol").rename({"b3_symbol": "provider_symbol"})).select(
        "ticker", "formation_date", pl.col("ret").alias("ret_b3"))
    allw = allw.join(ry, on=["ticker", "formation_date"]).join(rb, on=["ticker", "formation_date"]).with_columns(
        (pl.col("ret_b3") - pl.col("ret_yahoo")).alias("diff"))
    allw.write_parquet(O / "validacao_janelas_todas.parquet")
    both = allw.filter(pl.col("diff").is_not_null())
    worst = both.sort(pl.col("diff").abs(), descending=True).head(60)
    events = pl.read_parquet(O / "eventos_vinculados.parquet")
    worst = worst.join(events.join(worst.select(pl.col("b3_symbol").alias("provider_symbol"), "entry", "exit"), on="provider_symbol")
                       .filter(pl.col("date").is_between(pl.col("entry"), pl.col("exit"), closed="right"))
                       .group_by("provider_symbol", "entry").agg(pl.col("label").str.join("+").alias("events_in_window")),
                       left_on=["b3_symbol", "entry"], right_on=["provider_symbol", "entry"], how="left")
    worst.write_csv(O / "maiores_diferencas.csv")
    # 3. Liquidity in both sources.
    v7dates = formation_dates(date(2011, 6, 30), date(2026, 6, 30))
    ly = yahoo_liquidity(candidates, yahoo, calendar, v7dates, {})
    lb = yahoo_liquidity(candidates.with_columns((pl.col("ticker") + ".B3").alias("provider_symbol")), b3, calendar, v7dates, {})
    keys = ["company_id", "instrument_id", "formation_date"]
    cols = ["presence", "coverage_fraction", "full_history", "calculable", "mean_daily_volume", "liquidity_95"]
    liq = ly.select(keys + cols).join(lb.select(keys + cols), on=keys, how="full", coalesce=True, suffix="_b3")
    liq.write_parquet(O / "validacao_liquidez.parquet")
    both_liq = liq.filter(pl.col("calculable") & pl.col("calculable_b3"))
    # 4. Breaks for unrecorded events vs Yahoo's daily return on the same session.
    y = (yahoo.filter(pl.col("volume") > 0).sort("provider_symbol", "date")
         .with_columns(pl.col("date").shift(1).over("provider_symbol").alias("y_prev"),
                       (pl.col("adjusted_close") / pl.col("adjusted_close").shift(1).over("provider_symbol")).log().alias("y_log"))
         .join(pairs.select("provider_symbol", "b3_symbol"), on="provider_symbol").select(pl.col("b3_symbol").alias("provider_symbol"), "date", "y_prev", "y_log"))
    raw = series.sort("provider_symbol", "date").with_columns(pl.col("date").shift(1).over("provider_symbol").alias("prev"))
    checked = (raw.filter(pl.col("break_reason").is_in(["unrecorded_stock_event", "unrecorded_cash_event"]))
               .join(y, on=["provider_symbol", "date"], how="inner").filter(pl.col("y_prev") == pl.col("prev"))
               .with_columns((pl.col("log_gross") - pl.col("y_log")).abs().alias("gap")))
    breaks_vs_yahoo = checked.group_by("break_reason").agg(pl.len().alias("comparable"), (pl.col("gap") > 0.02).sum().alias("diverge_over_2pct"),
                                                           pl.col("gap").median().alias("median_abs_log_gap")).sort("break_reason").to_dicts()
    result = {
        "b3_bars_outside_v7_calendar": outside.height, "b3_days_outside_v7_calendar": sorted(str(d) for d in outside["date"].unique().to_list()),
        "v7_windows_observed": v7.height, "v7_windows_with_b3_return": int(w["ret_b3"].is_not_null().sum()),
        "v7_windows_b3_segment_break": int((w["entry_seg"] != w["exit_seg"]).fill_null(False).sum()),
        "v7_windows_tickers_with_b3_return": int(w.filter(pl.col("ret_b3").is_not_null())["ticker"].n_unique()),
        "v7_windows_diff": summary(w["diff"]),
        "v7_windows_correlation": float(w.drop_nulls(["diff"]).select(pl.corr("ret_b3", "ret_yahoo")).item()),
        "all_windows_pairs": pairs.height, "all_windows_both": both.height, "all_windows_diff": summary(allw["diff"]),
        "all_windows_diff_by_year": both.group_by(pl.col("formation_date").dt.year().alias("year")).agg(
            pl.len().alias("n"), pl.col("diff").abs().median().alias("median_abs"), (pl.col("diff").abs() <= 0.01).mean().alias("share_le_1pp")).sort("year").to_dicts(),
        "liquidity_rows_both_calculable": both_liq.height,
        "liquidity_decision_agreement": float((both_liq["liquidity_95"] == both_liq["liquidity_95_b3"]).mean()),
        "liquidity_yahoo_only": int((both_liq["liquidity_95"] & ~both_liq["liquidity_95_b3"]).sum()),
        "liquidity_b3_only": int((~both_liq["liquidity_95"] & both_liq["liquidity_95_b3"]).sum()),
        "presence_diff": summary(both_liq["presence_b3"] - both_liq["presence"]),
        "mean_daily_volume_ratio_median": float((both_liq["mean_daily_volume_b3"] / both_liq["mean_daily_volume"]).median()),
        "unrecorded_event_breaks_vs_yahoo_daily_return": breaks_vs_yahoo,
    }
    (O / "validacao.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
