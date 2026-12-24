"""Common formation dates: statement selection, carried instruments, calendar and quarter-ahead returns."""
from datetime import date

import polars as pl
import pytest

from marketdata.services.formation_panel import assemble, build_returns, formation_dates, market_calendar, quarter_end, select_statements

MARKET_VALUES = dict(instrument_id="I1", ticker="AAA3", isin="BRAAA", provider_symbol="AAA3.SA", selection_status="selected",
                     presence=0.99, calculable=True, coverage_fraction=1.0, full_history=True, mean_daily_volume=1e6, liquidity_95=True,
                     window_start="2021-01-01", window_end="2021-12-31", expected_sessions=250, covered_sessions=250, traded_sessions=248,
                     occurrence_start="2011-01-03", occurrence_end="2025-12-30")


def observation(company, reference, known, version=1, document=None, selected=True, **extra):
    market = MARKET_VALUES if selected else {k: None for k in MARKET_VALUES} | {"selection_status": "unavailable"}
    return dict(company_id=company, reference_date=reference, knowledge_date=known + "T00:00:00", filing_version=version,
                observation_document=document or f"{company}-{reference}-v{version}", assets=100.0, return_yahoo_adj_3m=0.5,
                entry_3m=date(2020, 1, 1), **market, **extra)


def panel():
    return pl.DataFrame([
        observation("A", "2021-12-31", "2022-03-20"),          # DFP, known before 2022-03-31
        observation("A", "2022-03-31", "2022-05-10"),          # Q1 ITR
        observation("A", "2021-12-31", "2022-08-01", version=2),  # refiled DFP after the Q2 ITR: must not win at 2022-09-30
        observation("A", "2022-06-30", "2022-07-28"),          # Q2 ITR
        observation("B", "2022-03-31", "2022-05-12"),
        observation("B", "2022-06-30", "2022-08-10", selected=False),  # instrument missing: carried from Q1
        observation("C", "2021-06-30", "2021-08-01"),          # too old for 2022-06-30 (365 days)
    ], infer_schema_length=None)


def prices():
    rows = []
    start = date(2022, 3, 25)
    for i in range(0, 300):  # through January 2023, so the 2022-09-30 window completes
        day = date.fromordinal(start.toordinal() + i)
        if day.weekday() >= 5 or day == date(2022, 4, 1):  # weekends and one holiday (no trades anywhere)
            continue
        for symbol in ["AAA3.SA", "BBB3.SA", "CCC3.SA"]:
            volume = 0 if (symbol == "AAA3.SA" and day == date(2022, 10, 3)) else 1000
            rows.append(dict(provider_symbol=symbol, date=day, adjusted_close=10.0 + i * 0.1, close=20.0, volume=volume))
    return pl.DataFrame(rows)


def test_quarter_end_and_dates():
    assert quarter_end(date(2022, 2, 10)) == date(2022, 3, 31) and quarter_end(date(2022, 12, 31), 1) == date(2023, 3, 31)
    assert formation_dates(date(2022, 3, 31), date(2022, 9, 30)) == [date(2022, 3, 31), date(2022, 6, 30), date(2022, 9, 30)]


def test_selection_prefers_newest_reference_and_respects_knowledge_and_age():
    out = select_statements(panel(), formation_dates(date(2022, 3, 31), date(2022, 9, 30)), 365)
    a = {str(r["formation_date"]): (r["reference_date"], r["filing_version"]) for r in out.filter(pl.col("company_id") == "A").iter_rows(named=True)}
    assert a == {"2022-03-31": ("2021-12-31", 1), "2022-06-30": ("2022-03-31", 1), "2022-09-30": ("2022-06-30", 1)}
    c = out.filter(pl.col("company_id") == "C")
    assert c["formation_date"].to_list() == [date(2022, 3, 31), date(2022, 6, 30)]  # 2022-09-30 is 457 days after reference
    assert "entry_3m" not in out.columns and "next_formation_date" in out.columns


def test_instrument_carried_from_latest_selected_observation():
    out = select_statements(panel(), [date(2022, 9, 30)], 365)
    b = out.filter(pl.col("company_id") == "B").row(0, named=True)
    assert b["reference_date"] == "2022-06-30" and b["instrument_id"] == "I1" and b["instrument_carried_from"] == "2022-03-31"
    assert out.filter(pl.col("company_id") == "A")["instrument_carried_from"][0] is None


def test_calendar_and_returns():
    p = prices()
    calendar = market_calendar(p, minimum_symbols=2)
    assert date(2022, 4, 1) not in calendar["date"].to_list() and date(2022, 4, 4) in calendar["date"].to_list()
    formation = select_statements(panel(), [date(2022, 3, 31), date(2022, 6, 30), date(2022, 9, 30)], 365)
    returns, renames = build_returns(formation, p, calendar)
    a1 = returns.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert a1["entry"] == date(2022, 4, 4) and a1["target"] == date(2022, 6, 30) and a1["exit"] == date(2022, 6, 30)
    assert a1["return_status"] == "observed" and abs(a1["return_yahoo_adj"] - (a1["exit_adjusted"] / a1["entry_adjusted"] - 1)) < 1e-12
    a3 = returns.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 9, 30))).row(0, named=True)
    assert a3["entry"] == date(2022, 10, 3) and a3["return_status"] == "observed_without_volume_at_endpoint" and a3["technical_available"]
    assert a3["exit"] == date(2023, 1, 2) and not a3["entry_traded"] and a3["exit_traded"]
    short = build_returns(formation, p.filter(pl.col("date") < date(2022, 12, 1)), market_calendar(p.filter(pl.col("date") < date(2022, 12, 1)), 2))[0]
    assert short.filter(pl.col("formation_date") == date(2022, 9, 30))["return_status"].unique().to_list() == ["window_not_complete_in_calendar"]
    assert renames["return_yahoo_adj"] == "return_yahoo_adj_3m"


def test_assemble_merges_returns_and_yahoo_span():
    merged, returns, calendar = assemble(panel(), prices(), [date(2022, 3, 31), date(2022, 6, 30)], 365, 2)
    assert merged.height == returns.height and "return_yahoo_adj_3m" in merged.columns and "cotahist_occurrence_start" in merged.columns
    assert merged["occurrence_start"][0] == "2022-03-25"
    with pytest.raises(ValueError, match="formation columns"):
        select_statements(merged, [date(2022, 3, 31)], 365)


# --- v6: instrument policy from provider bars (ON > PN > units) and benchmark -------------------

from marketdata.services.formation_panel import select_instruments, yahoo_liquidity


def v6_prices(skip=None):
    """Weekdays from 2021-01-04 for ON/PN/UNT of company A, PN of B, a filler and an index."""
    skip = skip or {}
    rows, start = [], date(2021, 1, 4)
    for i in range(0, 790):
        day = date.fromordinal(start.toordinal() + i)
        if day.weekday() >= 5:
            continue
        for symbol, volume in [("AAA3.SA", 100), ("AAA4.SA", 5000), ("AAA11.SA", 50), ("BBB4.SA", 10), ("FILL3.SA", 1)]:
            if day in skip.get(symbol, set()):
                continue
            rows.append(dict(provider_symbol=symbol, date=day, adjusted_close=10.0 + i * 0.01, close=10.0, volume=volume))
        rows.append(dict(provider_symbol="^BVSP", date=day, adjusted_close=100.0 + i * 0.1, close=100.0, volume=0))
    return pl.DataFrame(rows)


def v6_candidates(on_from=date(2021, 1, 4)):
    base = dict(isin="BRX", left_censored=False, valid_to=None, predecessor_ticker=None, issuer_name="X")
    rows = [dict(base, company_id="A", ticker="AAA3", share_class="ON", valid_from=on_from, provider_symbol="AAA3.SA", instrument_id="iA3"),
            dict(base, company_id="A", ticker="AAA4", share_class="PN", valid_from=date(2021, 1, 4), provider_symbol="AAA4.SA", instrument_id="iA4"),
            dict(base, company_id="A", ticker="AAA11", share_class="UNT", valid_from=date(2021, 1, 4), provider_symbol="AAA11.SA", instrument_id="iA11"),
            dict(base, company_id="B", ticker="BBB4", share_class="PN", valid_from=date(2021, 1, 4), provider_symbol="BBB4.SA", instrument_id="iB4"),
            dict(base, company_id="B", ticker="BBB3", share_class="ON", valid_from=date(2021, 1, 4), provider_symbol="BBB3.SA", instrument_id="iB3"),
            dict(base, company_id="C", ticker="CCC3", share_class="ON", valid_from=date(2021, 1, 4), valid_to=date(2021, 6, 30), provider_symbol="CCC3.SA", instrument_id="iC3")]
    return pl.DataFrame(rows, schema_overrides={"valid_to": pl.Date})


def v6_measures(prices=None, candidates=None, dates=(date(2022, 3, 31), date(2022, 6, 30))):
    p = (prices if prices is not None else v6_prices()).filter(pl.col("provider_symbol") != "^BVSP")
    cal = market_calendar(p, 1)
    m = yahoo_liquidity(candidates if candidates is not None else v6_candidates(), p, cal, list(dates), {"minimum_presence": 0.95, "minimum_coverage": 1.0})
    return m, cal


def test_yahoo_liquidity_window_counts_and_history():
    m, cal = v6_measures()
    a3 = m.filter((pl.col("ticker") == "AAA3") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    expected = cal.filter(pl.col("date").is_between(date(2021, 3, 31), date(2022, 3, 30))).height
    assert a3["window_start"] == "2021-03-31" and a3["window_end"] == "2022-03-30" and a3["expected_sessions"] == expected
    assert a3["covered_sessions"] == expected and a3["traded_sessions"] == expected and a3["presence"] == 1.0 and a3["liquidity_95"]
    assert abs(a3["mean_daily_volume"] - 1000.0) < 1e-9 and a3["full_history"] and a3["calculable"]
    b3 = m.filter(pl.col("ticker") == "BBB3").row(0, named=True)  # no provider series
    assert not b3["calculable"] and not b3["liquidity_95"] and b3["expected_sessions"] > 0 and b3["traded_sessions"] == 0
    assert m.filter(pl.col("ticker") == "CCC3").height == 0  # not listed at the formation dates
    late, _ = v6_measures(candidates=v6_candidates(on_from=date(2021, 9, 1)))
    a3late = late.filter((pl.col("ticker") == "AAA3") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert not a3late["full_history"] and not a3late["liquidity_95"]
    gaps = {"AAA3.SA": {d for d in cal["date"].to_list() if date(2021, 6, 1) <= d <= date(2021, 7, 30)}}
    gapped, _ = v6_measures(prices=v6_prices(gaps))
    g = gapped.filter((pl.col("ticker") == "AAA3") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert g["coverage_fraction"] < 1 and not g["liquidity_95"]


def test_selection_prefers_on_then_pn_then_unit_and_records_reasons():
    m, cal = v6_measures()
    keys = pl.DataFrame({"company_id": ["A", "B", "C", "D"], "formation_date": [date(2022, 3, 31)] * 4})
    s = select_instruments(m, keys, {})
    row = {r["company_id"]: r for r in s.iter_rows(named=True)}
    assert row["A"]["ticker"] == "AAA3" and row["A"]["selection_reason"] == "on_selected" and row["A"]["selection_status"] == "selected"
    assert row["A"]["best_other_class_ticker"] == "AAA4" and abs(row["A"]["best_other_class_volume_ratio"] - 50) < 1e-9  # PN 50x more traded
    assert row["B"]["ticker"] == "BBB4" and row["B"]["selection_reason"] == "pn_fallback"
    assert row["C"]["selection_reason"] == "no_listed_candidate" and row["C"]["instrument_id"] is None and row["D"]["candidate_count"] == 0
    assert select_instruments(m.filter(pl.col("ticker") != "AAA3"), keys.head(1), {})["ticker"][0] == "AAA4"
    u = select_instruments(m.filter(~pl.col("ticker").is_in(["AAA3", "AAA4"])), keys.head(1), {}).row(0, named=True)
    assert u["ticker"] == "AAA11" and u["selection_reason"] == "unit_fallback"
    illiquid = m.with_columns(pl.when(pl.col("company_id") == "A").then(False).otherwise(pl.col("liquidity_95")).alias("liquidity_95"))
    x = select_instruments(illiquid, keys.head(1), {}).row(0, named=True)
    assert x["selection_status"] == "unavailable" and x["ticker"] is None and x["candidate_ticker"] == "AAA3" and x["selection_reason"] == "below_threshold"
    assert x["presence"] == 1.0 and x["window_end"] == "2022-03-30"
    volume_first = select_instruments(m, keys.head(1), {"class_priority": [["ON", "PN", "PNA", "PNB", "PNC", "PND", "UNT"]]})
    assert volume_first["ticker"][0] == "AAA4"


def test_assemble_with_policy_and_benchmark():
    obs = []
    for company in ["A", "B"]:
        obs += [observation(company, "2021-12-31", "2022-03-20"), observation(company, "2022-03-31", "2022-05-10")]
    panel = pl.DataFrame(obs, infer_schema_length=None)
    extras = {}
    merged, returns, calendar = assemble(panel, v6_prices(), [date(2022, 3, 31), date(2022, 6, 30)], 365, 1,
                                         candidates=v6_candidates(), policy={}, benchmark_symbol="^BVSP", extras=extras)
    assert "^BVSP" not in returns["provider_symbol"].drop_nulls().to_list() and "measures" in extras
    a = merged.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert a["ticker"] == "AAA3" and a["v10d_ticker"] == "AAA3" and a["instrument_carried_from"] is None and a["occurrence_start"] == "2021-01-04"
    assert a["return_status_3m"] == "observed" and a["benchmark_available_3m"]
    assert abs(a["excess_return_3m"] - (a["return_yahoo_adj_3m"] - a["benchmark_return_3m"])) < 1e-12
    assert abs(a["benchmark_return_3m"] - (a["benchmark_exit_adjusted_3m"] / a["benchmark_entry_adjusted_3m"] - 1)) < 1e-12
    b = merged.filter((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert b["ticker"] == "BBB4" and b["selection_reason"] == "pn_fallback"
    # Volume-first alternative on the same eligible set: PN 50x more traded wins for A.
    alt, _, _ = assemble(panel, v6_prices(), [date(2022, 3, 31)], 365, 1, candidates=v6_candidates(),
                         policy={"alternative_class_priority": [["ON", "PN", "PNA", "PNB", "PNC", "PND", "UNT"]]}, benchmark_symbol="^BVSP", flag_horizon=True)
    a2 = alt.filter(pl.col("company_id") == "A").row(0, named=True)
    assert a2["ticker"] == "AAA3" and a2["alt_ticker"] == "AAA4" and a2["alt_differs"] and a2["alt_return_status_3m"] == "observed"
    assert abs(a2["alt_excess_return_3m"] - (a2["alt_return_yahoo_adj_3m"] - a2["benchmark_return_3m"])) < 1e-12
    b2 = alt.filter(pl.col("company_id") == "B").row(0, named=True)
    assert b2["alt_ticker"] == "BBB4" and not b2["alt_differs"]
    # The panel's last reference is 2022-03-31: the 2022-03-31 date (previous quarter 2021-12-31) is inside the horizon.
    assert not a2["beyond_panel_reference_horizon"]
    late, _, _ = assemble(panel, v6_prices(), [date(2022, 9, 30)], 365, 1, candidates=v6_candidates(), policy={}, flag_horizon=True)
    assert late["beyond_panel_reference_horizon"].all()  # quarter ended 2022-06-30 is not in the panel
    # Risk-free: rates dated from the entry up to the day before the exit compound into the window return.
    days = [date.fromordinal(date(2021, 1, 4).toordinal() + i) for i in range(800)]
    rates = pl.DataFrame({"date": [d for d in days if d.weekday() < 5], "rate": 0.01})
    rf, _, _ = assemble(panel, v6_prices(), [date(2022, 3, 31)], 365, 1, candidates=v6_candidates(), policy={}, risk_free=rates)
    r = rf.filter(pl.col("company_id") == "A").row(0, named=True)
    n = rates.filter((pl.col("date") >= r["entry_3m"]) & (pl.col("date") < r["exit_3m"])).height
    assert abs(r["risk_free_return_3m"] - (1.0001 ** n - 1)) < 1e-12 and abs(r["excess_rf_return_3m"] - (r["return_yahoo_adj_3m"] - r["risk_free_return_3m"])) < 1e-12
    from marketdata.services.formation_panel import risk_free_between
    w = pl.DataFrame({"a": [date(2021, 1, 4), date(2020, 1, 1)], "b": [date(2021, 1, 6), date(2021, 1, 6)]})
    x = risk_free_between(w, rates, "a", "b", "rf")
    assert abs(x["rf"][0] - (1.0001 ** 2 - 1)) < 1e-12 and x["rf"][1] is None  # second window starts before the series
    # Without the policy keys the original path runs: v10d instrument and the Yahoo span as occurrence.
    plain, _, _ = assemble(panel, v6_prices().filter(pl.col("provider_symbol") != "^BVSP"), [date(2022, 3, 31)], 365, 1)
    assert "selection_reason" not in plain.columns and "benchmark_return_3m" not in plain.columns and "cotahist_occurrence_start" in plain.columns


def test_a_panel_without_the_ticker_column_gives_the_same_formation_without_v10d_ticker():
    """Live releases after the capitalização única drop the panel's ``ticker`` (PENDENCIAS_PROXIMA_VERSAO.md, 0i): the statements, the carried
    instrument and the measured selection are the same, and only the copy of that column (``ticker`` without a policy, ``v10d_ticker`` with one) goes."""
    dates = formation_dates(date(2022, 3, 31), date(2022, 9, 30))
    full, slim = select_statements(panel(), dates, 365), select_statements(panel().drop("ticker"), dates, 365)
    assert "ticker" in full.columns and "ticker" not in slim.columns
    assert slim.equals(full.drop("ticker"))
    obs = []
    for company in ["A", "B"]:
        obs += [observation(company, "2021-12-31", "2022-03-20"), observation(company, "2022-03-31", "2022-05-10")]
    with_ticker = pl.DataFrame(obs, infer_schema_length=None)
    run = lambda p: assemble(p, v6_prices(), [date(2022, 3, 31), date(2022, 6, 30)], 365, 1, candidates=v6_candidates(), policy={}, benchmark_symbol="^BVSP")
    (merged, returns, calendar), (merged_slim, returns_slim, calendar_slim) = run(with_ticker), run(with_ticker.drop("ticker"))
    assert "v10d_ticker" in merged.columns and "v10d_ticker" not in merged_slim.columns
    assert merged_slim.equals(merged.drop("v10d_ticker")) and returns_slim.equals(returns) and calendar_slim.equals(calendar)
    assert merged_slim["ticker"].to_list() == merged["ticker"].to_list()  # the measured instrument's ticker stays


def test_supplementary_series_fill_calendar_carry_source_and_break_windows():
    """B3 series for a candidate without provider bars: calendar from provider prices only, days
    without trades filled with volume 0, price source carried, and windows across an adjustment
    break unavailable."""
    from marketdata.services.formation_panel import with_supplementary
    obs = []
    for company in ["A", "B"]:
        obs += [observation(company, "2021-12-31", "2022-03-20"), observation(company, "2022-03-31", "2022-05-10")]
    panel = pl.DataFrame(obs, infer_schema_length=None)
    base = v6_prices().filter(pl.col("provider_symbol") != "BBB4.SA")
    days = sorted(base.filter(pl.col("provider_symbol") == "AAA3.SA")["date"].to_list())
    rows = [dict(provider_symbol="BBB4.B3", date=d, close=10.0, adjusted_close=10.0 + i * 0.01, volume=10, price_source="b3_cotahist_total_return",
                 adjustment_segment=0 if d < date(2022, 8, 1) else 1)
            for i, d in enumerate(days) if d.weekday() != 2 or d < date(2021, 6, 1)]  # no Wednesday trades after 2021-06
    # Plus one B3 bar on a day the provider calendar lacks (a Sunday here): dropped.
    supplementary = pl.DataFrame(rows + [dict(provider_symbol="BBB4.B3", date=date(2022, 5, 1), close=10.0, adjusted_close=10.0, volume=10,
                                              price_source="b3_cotahist_total_return", adjustment_segment=0)]).sort("date")
    candidates = v6_candidates().with_columns(pl.when(pl.col("ticker") == "BBB4").then(pl.lit("BBB4.B3")).otherwise(pl.col("provider_symbol")).alias("provider_symbol"))
    cal = market_calendar(base.filter(pl.col("provider_symbol") != "^BVSP"), 1)
    combined = with_supplementary(base.filter(pl.col("provider_symbol") != "^BVSP"), supplementary, cal)
    b3 = combined.filter(pl.col("provider_symbol") == "BBB4.B3")
    late_wednesdays = b3.filter((pl.col("date").dt.weekday() == 3) & (pl.col("date") >= date(2021, 6, 1)))
    assert date(2022, 5, 1) not in b3["date"].to_list() and late_wednesdays.height > 50 and late_wednesdays["volume"].max() == 0
    assert combined.filter(pl.col("provider_symbol") == "AAA3.SA")["price_source"].unique().to_list() == ["yahoo_chart_adjusted_close"]
    with pytest.raises(ValueError, match="already in provider prices"):
        with_supplementary(base, supplementary.with_columns(pl.lit("AAA3.SA").alias("provider_symbol")), cal)
    extras = {}
    merged, returns, calendar = assemble(panel, base, [date(2022, 3, 31), date(2022, 6, 30)], 365, 1, candidates=candidates, policy={},
                                         benchmark_symbol="^BVSP", extras=extras, supplementary=supplementary)
    assert calendar["date"].to_list() == cal["date"].to_list()
    b = {r["formation_date"]: r for r in merged.filter(pl.col("company_id") == "B").iter_rows(named=True)}
    # Wednesdays without trades: presence 0.8 for the B3 PN, below the 95% threshold -> no instrument.
    assert b[date(2022, 3, 31)]["selection_reason"] == "below_threshold"
    a = merged.filter(pl.col("company_id") == "A").row(0, named=True)
    assert a["entry_price_source_3m"] == "yahoo_chart_adjusted_close" and a["return_status_3m"] == "observed"
    # Same series, traded every day: selected, observed in the first window, break in the second.
    full = pl.DataFrame([dict(r) for r in rows] + [dict(provider_symbol="BBB4.B3", date=d, close=10.0, adjusted_close=10.0, volume=10,
                                                        price_source="b3_cotahist_total_return", adjustment_segment=0 if d < date(2022, 8, 1) else 1)
                                                   for d in days if d.weekday() == 2 and d >= date(2021, 6, 1)]).sort("date")
    merged, _, _ = assemble(panel, base, [date(2022, 3, 31), date(2022, 6, 30)], 365, 1, candidates=candidates, policy={}, benchmark_symbol="^BVSP",
                            supplementary=full)
    b = {r["formation_date"]: r for r in merged.filter(pl.col("company_id") == "B").iter_rows(named=True)}
    assert b[date(2022, 3, 31)]["provider_symbol"] == "BBB4.B3" and b[date(2022, 3, 31)]["return_status_3m"] == "observed"
    assert b[date(2022, 3, 31)]["entry_price_source_3m"] == "b3_cotahist_total_return"
    assert b[date(2022, 6, 30)]["return_status_3m"] == "adjustment_break_in_window" and b[date(2022, 6, 30)]["return_yahoo_adj_3m"] is None
    assert not b[date(2022, 6, 30)]["technical_available_3m"]


# --- v9: return corrections (B3 total return replacing audited provider windows) ------------------

from marketdata.services.formation_panel import apply_return_corrections, CORRECTION_COLUMNS


def correction_frame(**patch):
    row = dict(company_id="A", formation_date=date(2022, 3, 31), entry=date(2022, 4, 4), exit=date(2022, 6, 30), entry_adjusted=20.0, exit_adjusted=25.0,
               entry_volume=100.0, exit_volume=50.0, entry_segment=3, exit_segment=3, evidence="dividendo ausente no Yahoo", provider_symbol="AAA3.SA")
    return pl.DataFrame([{**row, **patch}])


def returns_with_benchmark():
    formation = select_statements(panel(), [date(2022, 3, 31), date(2022, 6, 30)], 365)
    p = prices()
    index = p.filter(pl.col("provider_symbol") == "AAA3.SA").with_columns(pl.lit("^BVSP").alias("provider_symbol"), (pl.col("adjusted_close") * 3).alias("adjusted_close"))
    days = [date.fromordinal(date(2022, 3, 1).toordinal() + i) for i in range(400)]
    rates = pl.DataFrame({"date": [d for d in days if d.weekday() < 5], "rate": 0.01})
    return build_returns(formation, p, market_calendar(p, 2), benchmark=index, risk_free=rates)[0]


def test_return_correction_replaces_return_prices_source_and_excess():
    returns = returns_with_benchmark()
    out = apply_return_corrections(returns, correction_frame(), source={"snapshot": "correcoes.csv", "chart_sha256": "x"})
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    before, row = returns.filter(key).row(0, named=True), out.filter(key).row(0, named=True)
    assert abs(row["return_yahoo_adj"] - 0.25) < 1e-12 and row["entry_adjusted"] == 20.0 and row["exit_adjusted"] == 25.0
    assert row["entry_price_source"] == row["exit_price_source"] == "b3_cotahist_total_return" and row["provider_symbol"] == "AAA3.SA"
    assert row["return_original"] == before["return_yahoo_adj"] and row["entry_adjusted_original"] == before["entry_adjusted"]
    assert abs(row["return_correction"] - (0.25 - before["return_yahoo_adj"])) < 1e-12 and row["return_correction_evidence"] == "dividendo ausente no Yahoo"
    assert abs(row["excess_return"] - (0.25 - row["benchmark_return"])) < 1e-12 and abs(row["excess_rf_return"] - (0.25 - row["risk_free_return"])) < 1e-12
    others = out.filter(~key)
    assert others.select(CORRECTION_COLUMNS).null_count().row(0) == (others.height,) * len(CORRECTION_COLUMNS)
    assert others.select(returns.columns).equals(returns.filter(~key))  # untouched rows keep every value


def test_return_correction_checks_fail_loudly():
    returns = build_returns(select_statements(panel(), [date(2022, 3, 31), date(2022, 9, 30)], 365), prices(), market_calendar(prices(), 2))[0]
    for patch, message in [(dict(exit=date(2022, 7, 1)), "datas"), (dict(exit_segment=4), "segmento"), (dict(entry_volume=0.0), "volume"),
                           (dict(entry_adjusted=-1.0), "preços"), (dict(evidence=" "), "evidência"), (dict(provider_symbol="AAA4.SA"), "outro símbolo"),
                           (dict(company_id="Z"), "sem janela")]:
        with pytest.raises(ValueError, match=message):
            apply_return_corrections(returns, correction_frame(**patch))
    gap = prices().filter(~((pl.col("provider_symbol") == "AAA3.SA") & (pl.col("date") == date(2022, 6, 30))))  # no provider close at the exit
    missing = build_returns(select_statements(panel(), [date(2022, 3, 31)], 365), gap, market_calendar(gap, 2))[0]
    with pytest.raises(ValueError, match="retorno original"):
        apply_return_corrections(missing, correction_frame())
    with pytest.raises(ValueError, match="razão"):
        apply_return_corrections(returns, correction_frame().with_columns(pl.lit(0.3).alias("return")))
    with pytest.raises(ValueError, match="repetida"):
        apply_return_corrections(returns, pl.concat([correction_frame(), correction_frame()]))
    with pytest.raises(ValueError, match="sem as colunas"):
        apply_return_corrections(returns, correction_frame().drop("evidence"))
    # Non-strict (alternative instrument): a correction for another symbol is skipped.
    skipped = apply_return_corrections(returns, correction_frame(provider_symbol="AAA4.SA"), strict=False)
    assert skipped["return_correction"].null_count() == skipped.height


def test_a_window_priced_on_the_b3_series_takes_the_correction_of_that_series():
    # The provider of a .B3 symbol is the supplementary B3 series: the decided ex-day formula (B4) replaces its return in the same way.
    returns, key = returns_with_benchmark(), (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    symbol = correction_frame()["provider_symbol"][0].replace(".SA", ".B3") if "provider_symbol" in correction_frame().columns else "AAAA3.B3"
    direct = returns.with_columns(pl.when(key).then(pl.lit(symbol)).otherwise(pl.col("provider_symbol")).alias("provider_symbol"),
                                  *[pl.when(key).then(pl.lit("b3_cotahist_total_return")).otherwise(pl.col(c)).alias(c) for c in ("entry_price_source", "exit_price_source")])
    frame = correction_frame().with_columns(pl.lit(symbol).alias("provider_symbol"))
    row, plain = (apply_return_corrections(r, c).filter(key).row(0, named=True) for r, c in ((direct, frame), (returns, correction_frame())))
    assert row["return_yahoo_adj"] == plain["return_yahoo_adj"] and row["return_original"] == returns.filter(key)["return_yahoo_adj"].item()
    # a .B3 symbol priced by the provider, or the opposite, is a wrong frame
    with pytest.raises(ValueError, match="retorno original do provedor"):
        apply_return_corrections(direct.with_columns(pl.lit("yahoo_chart_adjusted_close").alias("entry_price_source")), frame)


def test_corrected_window_takes_the_b3_endpoints_as_traded():
    # Provider prices at both ends but no provider volume at the exit: the B3 correction (volume at both ends) makes it observed.
    returns = returns_with_benchmark()
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    stale = returns.with_columns(pl.when(key).then(False).otherwise(pl.col("exit_traded")).alias("exit_traded"),
                                 pl.when(key).then(pl.lit("observed_without_volume_at_endpoint")).otherwise(pl.col("return_status")).alias("return_status"))
    row = apply_return_corrections(stale, correction_frame()).filter(key).row(0, named=True)
    assert row["entry_traded"] and row["exit_traded"] and row["return_status"] == "observed"
    untouched = apply_return_corrections(stale, correction_frame()).filter(~key)
    assert untouched.select(stale.columns).equals(stale.filter(~key))


def test_assemble_without_corrections_has_no_correction_columns():
    merged, returns, _ = assemble(panel(), prices(), [date(2022, 3, 31), date(2022, 6, 30)], 365, 2)
    assert not any(c.startswith(tuple(CORRECTION_COLUMNS)) for c in merged.columns + returns.columns)
    fixed, _, _ = assemble(panel(), prices(), [date(2022, 3, 31), date(2022, 6, 30)], 365, 2, corrections=correction_frame())
    assert fixed.select(merged.columns).filter(pl.col("company_id") != "A").equals(merged.filter(pl.col("company_id") != "A"))
    assert fixed.filter(pl.col("return_correction_3m").is_not_null()).height == 1


# --- v11: typed return corrections (suspension, documented reconstruction, cash tender offer) and previous statements ------

from marketdata.services.formation_panel import SUSPENDED_STATUS, TYPED_CORRECTION_COLUMNS, select_previous_statements


def typed(kind, **patch):
    row = dict(company_id="A", formation_date=date(2022, 3, 31), entry=date(2022, 4, 4), exit=date(2022, 6, 30), entry_adjusted=20.0, exit_adjusted=25.0,
               entry_volume=100.0, exit_volume=50.0, evidence="fato relevante", correction_type=kind, provider_symbol="AAA3.SA")
    return pl.DataFrame([{**row, **patch}])


def test_typed_suspension_keeps_dates_and_original_but_removes_the_return():
    returns = returns_with_benchmark()
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    before = returns.filter(key).row(0, named=True)
    out = apply_return_corrections(returns, typed("suspend", entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None))
    row = out.filter(key).row(0, named=True)
    assert row["return_yahoo_adj"] is None and row["return_status"] == SUSPENDED_STATUS and not row["technical_available"]
    assert row["return_original"] == before["return_yahoo_adj"] and row["return_suspension"] == "fato relevante" and row["return_correction"] is None
    assert row["return_correction_type"] == "suspend" and row["excess_return"] is None and row["entry"] == before["entry"]
    assert row["entry_price_source"] == before["entry_price_source"]
    assert out.filter(~key).select(returns.columns).equals(returns.filter(~key))


def test_typed_documental_and_opa_replace_the_return_with_their_source():
    returns = returns_with_benchmark()
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    both = pl.concat([typed("documental"), typed("opa_cash_exit", formation_date=date(2022, 6, 30), entry=date(2022, 7, 1), exit=date(2022, 9, 30),
                                                    exit_volume=None)])
    out = apply_return_corrections(returns, both)
    doc = out.filter(key).row(0, named=True)
    assert abs(doc["return_yahoo_adj"] - 0.25) < 1e-12 and doc["entry_price_source"] == "documental_reconstruction" and doc["return_status"] == "observed"
    opa = out.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 6, 30))).row(0, named=True)
    assert opa["exit_price_source"] == "opa_cash_exit" and opa["exit_traded"] and opa["return_correction_type"] == "opa_cash_exit"
    assert set(TYPED_CORRECTION_COLUMNS) <= set(out.columns)


def test_typed_delisting_exits_take_their_sources():
    # B1 of 08/12/2026: share exchange (acquirer volume at the exit required) and last trade (no exit volume).
    returns = returns_with_benchmark()
    both = pl.concat([typed("delisting_exchange"), typed("delisting_last_trade", formation_date=date(2022, 6, 30), entry=date(2022, 7, 1),
                                                         exit=date(2022, 9, 30), exit_volume=None)])
    out = apply_return_corrections(returns, both)
    rows = {r["return_correction_type"]: r for r in out.filter(pl.col("company_id") == "A").iter_rows(named=True) if r["return_correction_type"]}
    assert rows["delisting_exchange"]["exit_price_source"] == "documental_share_exchange"
    assert rows["delisting_last_trade"]["exit_price_source"] == "last_trade_marked" and rows["delisting_last_trade"]["return_status"] == "observed"
    with pytest.raises(ValueError, match="volume B3 na saída"):
        apply_return_corrections(returns, typed("delisting_exchange", exit_volume=None))


def test_typed_corrections_fail_loudly():
    returns = returns_with_benchmark()
    for frame, message in [(typed("documental", exit_volume=0.0), "volume B3 na saída"), (typed("documental", entry_volume=0.0), "volume B3 na entrada"),
                           (typed("opa_cash_exit", exit=date(2022, 6, 1)), "datas"), (typed("suspend", evidence=""), "evidência"),
                           (typed("outro"), "desconhecido"), (typed("documental").drop("entry_volume"), "sem as colunas")]:
        with pytest.raises(ValueError, match=message):
            apply_return_corrections(returns, frame)
    b3 = correction_frame().with_columns(pl.lit("b3_series").alias("correction_type"))
    with pytest.raises(ValueError, match="B3 e correção tipada"):
        apply_return_corrections(returns, pl.concat([b3, typed("suspend")], how="diagonal_relaxed"))


def test_typed_succession_documental_has_its_own_source_and_needs_volume_at_both_ends():
    """v11.1 (E19): a window crossing a documented code succession, entry on the old code and exit on the new one."""
    returns = returns_with_benchmark()
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    out = apply_return_corrections(returns, typed("succession_documental"))
    row = out.filter(key).row(0, named=True)
    assert abs(row["return_yahoo_adj"] - 0.25) < 1e-12 and row["entry_price_source"] == row["exit_price_source"] == "documental_code_succession"
    assert row["return_status"] == "observed" and row["return_correction_type"] == "succession_documental" and row["exit_traded"]
    with pytest.raises(ValueError, match="volume B3 na saída"):
        apply_return_corrections(returns, typed("succession_documental", exit_volume=0.0))


def test_typed_b3_series_matches_the_untyped_path():
    returns = returns_with_benchmark()
    untyped = apply_return_corrections(returns, correction_frame())
    b3 = apply_return_corrections(returns, correction_frame().with_columns(pl.lit("b3_series").alias("correction_type")))
    assert b3.select(untyped.columns).equals(untyped) and b3["return_correction_type"].drop_nulls().to_list() == ["b3_series"]


def test_previous_statement_is_older_known_and_within_age():
    p = panel()
    chosen = select_statements(p, [date(2022, 9, 30)], 365).select(["company_id", "formation_date", "reference_date"])
    prev = select_previous_statements(p, chosen, 365)
    a = prev.filter(pl.col("company_id") == "A").row(0, named=True)
    assert a["reference_date"] == "2022-03-31" and "instrument_id" not in prev.columns
    assert prev.filter(pl.col("company_id") == "C").height == 0  # its only statement is the chosen one


def test_liquidity_volumes_from_b3_replace_provider_volume_only_for_liquidity():
    """v11 (E14): presence and mean volume of the liquidity filter from the B3 trades (COTAHIST), prices untouched."""
    from marketdata.services.formation_panel import b3_liquidity_prices
    p = v6_prices().filter(pl.col("provider_symbol") != "^BVSP")
    cal = market_calendar(p, 1)
    gap = [d for d in cal["date"].to_list() if date(2021, 6, 1) <= d <= date(2021, 7, 30)]
    # The provider reports zero volume on AAA3 for two months while the B3 had trades in every session.
    yahoo = p.with_columns(pl.when((pl.col("provider_symbol") == "AAA3.SA") & pl.col("date").is_in(gap)).then(0).otherwise(pl.col("volume")).alias("volume"))
    b3 = p.select("provider_symbol", "date", (pl.col("close") * pl.col("volume")).cast(pl.Float64).alias("financial_volume"))
    policy, dates = {"minimum_presence": 0.95, "minimum_coverage": 1.0}, [date(2022, 3, 31)]
    a_y = yahoo_liquidity(v6_candidates(), yahoo, cal, dates, policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    a_b = yahoo_liquidity(v6_candidates(), b3_liquidity_prices(yahoo, b3), cal, dates, policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    assert not a_y["liquidity_95"] and a_b["liquidity_95"] and a_b["presence"] == 1.0
    assert abs(a_b["mean_daily_volume"] - 1000.0) < 1e-9  # close = 1 and volume = R$ traded on the B3
    swapped = b3_liquidity_prices(p, b3.filter(pl.col("provider_symbol") != "BBB4.SA"))
    assert swapped.filter(pl.col("provider_symbol") == "BBB4.SA")["volume"].sum() == 0  # no B3 trade, not traded
    assert swapped.sort("provider_symbol", "date")["adjusted_close"].equals(p.sort("provider_symbol", "date")["adjusted_close"])


def succession_case():
    """Company D converts DDD4 into DDD3 on 2021-10-01 (no session between the codes); DDD3 had an illiquid earlier listing."""
    p = v6_prices().filter(pl.col("provider_symbol") != "^BVSP")
    days = p.filter(pl.col("provider_symbol") == "AAA3.SA").select("date", "adjusted_close", "close")
    switch = date(2021, 10, 1)
    old = days.filter(pl.col("date") < switch).with_columns(pl.lit("DDD4.SA").alias("provider_symbol"), pl.lit(200).alias("volume"))
    new = days.with_columns(pl.lit("DDD3.SA").alias("provider_symbol"), pl.when(pl.col("date") < switch).then(0).otherwise(300).alias("volume"))
    prices = pl.concat([p, old.select(p.columns), new.select(p.columns)], how="vertical_relaxed")
    base = dict(isin="BRD", valid_to=None, predecessor_ticker=None, issuer_name="D", company_id="D")
    extra = pl.DataFrame([dict(base, ticker="DDD4", share_class="PN", valid_from=date(2021, 1, 4), valid_to=date(2021, 9, 30), left_censored=True,
                               provider_symbol="DDD4.SA", instrument_id="iD4"),
                          dict(base, ticker="DDD3", share_class="ON", valid_from=switch, left_censored=False, provider_symbol="DDD3.SA", instrument_id="iD3")],
                         schema_overrides={"valid_to": pl.Date})
    candidates = pl.concat([v6_candidates(), extra.select(v6_candidates().columns)])
    successions = pl.DataFrame({"company_id": ["D"], "provider_symbol": ["DDD3.SA"], "predecessor_symbol": ["DDD4.SA"], "succession_date": ["2021-10-01"]})
    return prices, candidates, successions


def test_liquidity_successions_measure_the_successor_on_its_predecessor_sessions():
    """v11.1 (E19): the successor's history and sessions before the change come from the predecessor; selection validity untouched."""
    from marketdata.services.formation_panel import liquidity_successions
    prices, candidates, successions = succession_case()
    cal = market_calendar(prices, 1)
    policy, dates = {"minimum_presence": 0.95, "minimum_coverage": 1.0}, [date(2021, 6, 30), date(2022, 3, 31)]
    plain = yahoo_liquidity(candidates, prices, cal, dates, policy).filter(pl.col("company_id") == "D")
    c, p = liquidity_successions(candidates, prices, successions)
    linked = yahoo_liquidity(c, p, cal, dates, policy, volume_basis="b3_cotahist_financial_volume").filter(pl.col("company_id") == "D")
    before = plain.filter((pl.col("ticker") == "DDD3") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    after = linked.filter((pl.col("ticker") == "DDD3") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert not before["full_history"] and not before["liquidity_95"]
    assert after["full_history"] and after["liquidity_95"] and after["presence"] == 1.0 and after["volume_basis"] == "b3_cotahist_financial_volume"
    # Before the change the successor is measured on the predecessor's volume (200), not on its own illiquid bars.
    expected = cal.filter(pl.col("date").is_between(date(2021, 3, 31), date(2022, 3, 30)))
    share_old = expected.filter(pl.col("date") < date(2021, 10, 1)).height
    assert abs(after["mean_daily_volume"] - 10.0 * (200 * share_old + 300 * (expected.height - share_old)) / expected.height) < 1e-6
    # The listing validity that selects the instrument is unchanged: no successor row before the change.
    assert linked.filter((pl.col("ticker") == "DDD3") & (pl.col("formation_date") == date(2021, 6, 30))).height == 0
    assert p.filter(pl.col("provider_symbol") == "DDD4.SA").equals(prices.filter(pl.col("provider_symbol") == "DDD4.SA"))
    assert plain.filter(pl.col("ticker") != "DDD3").drop("volume_basis").equals(linked.filter(pl.col("ticker") != "DDD3").drop("volume_basis", "liquidity_from"))


def test_liquidity_successions_reject_an_undocumented_shape():
    from marketdata.services.formation_panel import liquidity_successions
    prices, candidates, successions = succession_case()
    with pytest.raises(ValueError, match="Sucessor"):
        liquidity_successions(candidates, prices, successions.with_columns(pl.lit("2021-10-04").alias("succession_date")))
    with pytest.raises(ValueError, match="Antecessor"):
        liquidity_successions(candidates, prices, successions.with_columns(pl.lit("AAA4.SA").alias("predecessor_symbol")))
    with pytest.raises(ValueError, match="sem pregões do antecessor"):
        liquidity_successions(candidates, prices.filter(pl.col("provider_symbol") != "DDD4.SA"), successions)
    with pytest.raises(ValueError, match="encadeada"):
        liquidity_successions(candidates, prices, pl.concat([successions, successions.with_columns(pl.lit("DDD4.SA").alias("provider_symbol"),
                                                                                              pl.lit("X.SA").alias("predecessor_symbol"))]))


def test_liquidity_without_v11_1_keys_keeps_the_provider_volume_label():
    prices, candidates, _ = succession_case()
    m = yahoo_liquidity(candidates, prices, market_calendar(prices, 1), [date(2022, 3, 31)], {})
    assert set(m["volume_basis"]) == {"yahoo_close_times_shares"} and "liquidity_from" not in m.columns


def listed_case():
    """Company D converts DDD4 into DDD3 on 2021-10-01, but DDD3 (ON) already traded thinly from the start (v11.2)."""
    prices, candidates, successions = succession_case()
    candidates = candidates.with_columns(pl.when(pl.col("ticker") == "DDD3").then(pl.lit(date(2021, 1, 4))).otherwise(pl.col("valid_from")).alias("valid_from"))
    return prices, candidates, successions.with_columns(pl.lit("true").alias("successor_listed_before"))


def test_listed_successor_keeps_its_own_sessions_until_the_conversion_and_the_predecessor_after():
    """v11.2: before the date the ON is measured on its own thin sessions; from the date on, on the predecessor's sessions before it."""
    from marketdata.services.formation_panel import liquidity_successions
    prices, candidates, successions = listed_case()
    cal = market_calendar(prices, 1)
    policy, dates = {"minimum_presence": 0.95, "minimum_coverage": 1.0}, [date(2021, 6, 30), date(2022, 3, 31)]
    with pytest.raises(ValueError, match="Sucessor"):
        liquidity_successions(candidates, prices, successions.drop("successor_listed_before"))
    plain = yahoo_liquidity(candidates, prices, cal, dates, policy).filter(pl.col("ticker") == "DDD3")
    c, p = liquidity_successions(candidates, prices, successions)
    linked = yahoo_liquidity(c, p, cal, dates, policy).filter(pl.col("ticker") == "DDD3")
    assert linked.columns == plain.columns  # alias columns never leak into the measures
    before_plain, before_linked = [f.filter(pl.col("formation_date") == dates[0]).row(0, named=True) for f in (plain, linked)]
    assert before_plain == before_linked and before_linked["presence"] == 0.0 and not before_linked["liquidity_95"]
    after_plain, after_linked = [f.filter(pl.col("formation_date") == dates[1]).row(0, named=True) for f in (plain, linked)]
    assert not after_plain["liquidity_95"] and after_linked["liquidity_95"] and after_linked["full_history"] and after_linked["presence"] == 1.0
    expected = cal.filter(pl.col("date").is_between(date(2021, 3, 31), date(2022, 3, 30)))
    old = expected.filter(pl.col("date") < date(2021, 10, 1)).height
    assert abs(after_linked["mean_daily_volume"] - 10.0 * (200 * old + 300 * (expected.height - old)) / expected.height) < 1e-6
    # The successor's own bars and the identity of the row are untouched.
    assert p.filter(pl.col("provider_symbol") == "DDD3.SA").equals(prices.filter(pl.col("provider_symbol") == "DDD3.SA"))
    assert after_linked["provider_symbol"] == "DDD3.SA" and p.filter(pl.col("provider_symbol") == "DDD3.SA|2021-10-01").height > 0
    other = lambda f: f.filter(pl.col("ticker") != "DDD3")
    assert other(yahoo_liquidity(candidates, prices, cal, dates, policy)).equals(other(yahoo_liquidity(c, p, cal, dates, policy)))


def test_listed_successor_rejects_a_shape_without_the_conversion_inside_its_listing():
    from marketdata.services.formation_panel import liquidity_successions
    prices, candidates, successions = listed_case()
    with pytest.raises(ValueError, match="atravesse"):
        liquidity_successions(candidates, prices, successions.with_columns(pl.lit("2020-10-01").alias("succession_date")))
    with pytest.raises(ValueError, match="sem pregões do antecessor"):
        liquidity_successions(candidates, prices.filter(pl.col("provider_symbol") != "DDD4.SA"), successions)


def chained_case():
    """DDD5 > DDD4 (plain, 2021-03-01) and then DDD4 > DDD3 (DDD3 already listed, 2021-10-01), as PCAR5 > PCAR4 > PCAR3 (v11.2)."""
    prices, candidates, successions = listed_case()
    early = prices.filter(pl.col("provider_symbol") == "DDD4.SA").filter(pl.col("date") < date(2021, 3, 1)).with_columns(pl.lit("DDD5.SA").alias("provider_symbol"))
    prices = pl.concat([prices.filter(~((pl.col("provider_symbol") == "DDD4.SA") & (pl.col("date") < date(2021, 3, 1)))), early], how="vertical_relaxed")
    base = dict(isin="BRD", predecessor_ticker=None, issuer_name="D", company_id="D", share_class="PN")
    rows = candidates.filter(pl.col("company_id") != "D").to_dicts() + [
        dict(base, ticker="DDD5", valid_from=date(2021, 1, 4), valid_to=date(2021, 2, 26), left_censored=True, provider_symbol="DDD5.SA", instrument_id="iD5"),
        dict(base, ticker="DDD4", valid_from=date(2021, 3, 1), valid_to=date(2021, 9, 30), left_censored=False, provider_symbol="DDD4.SA", instrument_id="iD4"),
        dict(base, ticker="DDD3", share_class="ON", valid_from=date(2021, 1, 4), valid_to=None, left_censored=False, provider_symbol="DDD3.SA", instrument_id="iD3")]
    sx = pl.DataFrame({"company_id": ["D", "D"], "provider_symbol": ["DDD4.SA", "DDD3.SA"], "predecessor_symbol": ["DDD5.SA", "DDD4.SA"],
                       "succession_date": ["2021-03-01", "2021-10-01"], "successor_listed_before": ["false", "true"]})
    return prices, pl.DataFrame(rows, schema=candidates.schema), sx


def test_a_plain_succession_may_be_followed_by_a_listed_conversion_of_its_successor():
    from marketdata.services.formation_panel import liquidity_successions
    prices, candidates, sx = chained_case()
    c, p = liquidity_successions(candidates, prices, sx)
    assert p.filter(pl.col("provider_symbol") == "DDD3.SA|2021-10-01").height > 0
    cal = market_calendar(prices, 1)
    m = yahoo_liquidity(c, p, cal, [date(2022, 3, 31)], {"minimum_presence": 0.95, "minimum_coverage": 1.0}).filter(pl.col("ticker") == "DDD3").row(0, named=True)
    assert m["liquidity_95"] and m["presence"] == 1.0 and m["provider_symbol"] == "DDD3.SA"
    # The other directions stay forbidden: the listed conversion before the plain succession, and two plain or two listed in a chain.
    with pytest.raises(ValueError, match="encadeada"):
        liquidity_successions(candidates, prices, sx.with_columns(pl.when(pl.col("provider_symbol") == "DDD3.SA").then(pl.lit("2021-02-01")).otherwise(pl.col("succession_date")).alias("succession_date")))
    with pytest.raises(ValueError, match="encadeada"):
        liquidity_successions(candidates, prices, sx.with_columns(pl.lit("false").alias("successor_listed_before")))
    with pytest.raises(ValueError, match="encadeada"):
        liquidity_successions(candidates, prices, sx.with_columns(pl.lit("true").alias("successor_listed_before")))


def test_typed_succession_with_rights_uses_the_succession_source_with_its_own_label():
    """v12.1 (Contax 31/12/2019): code succession inside the window plus subscription rights in the exit value."""
    returns = returns_with_benchmark()
    key = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))
    row = apply_return_corrections(returns, typed("succession_documental_rights")).filter(key).row(0, named=True)
    assert row["entry_price_source"] == row["exit_price_source"] == "documental_code_succession"
    assert row["return_correction_type"] == "succession_documental_rights" and row["return_status"] == "observed"
    with pytest.raises(ValueError, match="volume B3 na saída"):
        apply_return_corrections(returns, typed("succession_documental_rights", exit_volume=0.0))


def test_b3_trade_proves_an_endpoint_with_zero_provider_volume():
    """v12.4 endpoint_b3_trades: Yahoo volume 0 at the entry of AAA3 on 03/10/2022 is not proof of no trading; a B3 trade of the
    same symbol that session makes the end traded (entry_traded_b3), and without that trade the end stays untraded."""
    p = prices()
    calendar = market_calendar(p, minimum_symbols=2)
    formation = select_statements(panel(), [date(2022, 9, 30)], 365)
    trades = pl.DataFrame({"provider_symbol": ["AAA3.SA"], "date": [date(2022, 10, 3)]})
    out, names = build_returns(formation, p, calendar, trades=trades)
    a = out.filter(pl.col("company_id") == "A").row(0, named=True)
    assert a["return_status"] == "observed" and a["entry_traded"] and a["entry_traded_b3"] and not a["exit_traded_b3"]
    assert names["entry_traded_b3"] == "entry_traded_b3_3m"
    other = build_returns(formation, p, calendar, trades=trades.with_columns(pl.lit("BBB3.SA").alias("provider_symbol")))[0]
    assert other.filter(pl.col("company_id") == "A")["return_status"][0] == "observed_without_volume_at_endpoint"
    plain = build_returns(formation, p, calendar)[0]
    assert "entry_traded_b3" not in plain.columns


def test_minimum_history_days_accepts_a_shorter_listing_measured_on_its_own_window():
    """v14: with minimum_history_days, a listing of at least that age passes the history rule; presence uses the shorter window."""
    p = v6_prices().filter(pl.col("provider_symbol") != "^BVSP")
    cal = market_calendar(p, 1)
    candidates = v6_candidates(on_from=date(2021, 9, 1))
    policy = {"minimum_presence": 0.95, "minimum_coverage": 1.0}
    off = yahoo_liquidity(candidates, p, cal, [date(2022, 3, 31)], policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    on = yahoo_liquidity(candidates, p, cal, [date(2022, 3, 31)], policy | {"minimum_history_days": 182}).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    assert not off["full_history"] and not off["liquidity_95"]
    assert on["full_history"] and on["liquidity_95"] and on["history_days"] == 211 and on["presence"] == 1.0
    assert on["expected_sessions"] == cal.filter(pl.col("date").is_between(date(2021, 9, 1), date(2022, 3, 30))).height
    young = yahoo_liquidity(v6_candidates(on_from=date(2022, 1, 3)), p, cal, [date(2022, 3, 31)], policy | {"minimum_history_days": 182})
    assert not young.filter(pl.col("ticker") == "AAA3")["full_history"][0]


def test_fallback_tier_adds_rows_without_changing_a_main_choice():
    """v14: fallback_minimum_presence / fallback_minimum_history_days apply only where no candidate passes the main rule. An ON at
    ~92% presence does not displace a PN that passes 95%; alone, it is selected by the fallback tier (selection_tier)."""
    p = v6_prices().filter(pl.col("provider_symbol") != "^BVSP")
    quiet = pl.col("date").is_between(date(2021, 6, 1), date(2021, 6, 28)) & (pl.col("provider_symbol") == "AAA3.SA")
    p = p.with_columns(pl.when(quiet).then(0).otherwise(pl.col("volume")).alias("volume"))
    cal = market_calendar(p, 1)
    d = [date(2022, 3, 31)]
    keys = pl.DataFrame({"company_id": ["A"], "formation_date": d})
    strict = {"minimum_presence": 0.95, "minimum_coverage": 1.0}
    tiered = strict | {"fallback_minimum_presence": 0.90, "fallback_minimum_history_days": 182}
    m = yahoo_liquidity(v6_candidates(), p, cal, d, tiered)
    a3 = m.filter(pl.col("ticker") == "AAA3").row(0, named=True)
    assert 0.90 <= a3["presence"] < 0.95 and not a3["liquidity_95"] and a3["liquidity_fallback"]
    main = select_instruments(m, keys, tiered).row(0, named=True)
    assert main["ticker"] == "AAA4" and main["selection_reason"] == "pn_fallback" and main["selection_tier"] == "main"
    plain = select_instruments(yahoo_liquidity(v6_candidates(), p, cal, d, strict), keys, strict)
    assert plain["ticker"][0] == "AAA4" and "selection_tier" not in plain.columns
    alone = select_instruments(m.filter(pl.col("ticker") == "AAA3"), keys, tiered).row(0, named=True)
    assert alone["ticker"] == "AAA3" and alone["selection_tier"] == "fallback" and alone["selection_status"] == "selected"
    young = yahoo_liquidity(v6_candidates(on_from=date(2021, 9, 1)), v6_prices().filter(pl.col("provider_symbol") != "^BVSP"), cal, d, tiered)
    y = select_instruments(young.filter(pl.col("ticker") == "AAA3"), keys, tiered).row(0, named=True)
    assert y["ticker"] == "AAA3" and y["selection_tier"] == "fallback" and y["full_history"]
    both = select_instruments(young.filter(pl.col("ticker").is_in(["AAA3", "AAA4"])), keys, tiered).row(0, named=True)
    assert both["ticker"] == "AAA4" and both["selection_tier"] == "main"  # the young ON does not displace a PN with a full year


def test_b3_trade_sessions_count_when_the_provider_has_no_bar():
    """v15 presence_sessions = provider_or_b3_trade (B1 of the v14.1 review): Natura 2019 lost presence and coverage on 22 sessions with
    large B3 trades but no Yahoo bar. With the key, a session with a B3 trade counts as covered and traded; prices are untouched."""
    from marketdata.services.formation_panel import b3_liquidity_prices
    p = v6_prices().filter(pl.col("provider_symbol") != "^BVSP")
    cal = market_calendar(p, 1)
    gap = [d for d in cal["date"].to_list() if date(2021, 6, 1) <= d <= date(2021, 6, 30)]
    yahoo = p.filter(~((pl.col("provider_symbol") == "AAA3.SA") & pl.col("date").is_in(gap)))  # the provider misses a month of bars
    b3 = p.select("provider_symbol", "date", (pl.col("close") * pl.col("volume")).cast(pl.Float64).alias("financial_volume"),
                  pl.lit(10, pl.Int64).alias("quantity"))
    policy, dates = {"minimum_presence": 0.95, "minimum_coverage": 1.0}, [date(2022, 3, 31)]
    old = yahoo_liquidity(v6_candidates(), b3_liquidity_prices(yahoo, b3), cal, dates, policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    new_prices = b3_liquidity_prices(yahoo, b3, b3_sessions=True)
    new = yahoo_liquidity(v6_candidates(), new_prices, cal, dates, policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    assert not old["liquidity_95"] and old["coverage_fraction"] < 1.0
    assert new["liquidity_95"] and new["presence"] == 1.0 and new["coverage_fraction"] == 1.0
    assert new_prices.filter(pl.col("provider_symbol") == "AAA3.SA").height == p.filter(pl.col("provider_symbol") == "AAA3.SA").height
    no_trade = b3.with_columns(pl.when((pl.col("provider_symbol") == "AAA3.SA") & pl.col("date").is_in(gap)).then(0).otherwise(pl.col("quantity")).alias("quantity"))
    still = yahoo_liquidity(v6_candidates(), b3_liquidity_prices(yahoo, no_trade, b3_sessions=True), cal, dates, policy).filter(pl.col("ticker") == "AAA3").row(0, named=True)
    assert not still["liquidity_95"]  # no bar and no B3 trade: still missing


KEY = ["company_id", "formation_date"]


def test_untraded_end_rolls_to_the_nearest_traded_session():
    """v15 endpoint_roll_sessions (B2): AAA3 has no trade on 2022-10-03, the entry session of the 2022-09-30 formation; with roll = 3 the
    entry moves forward to the next traded session and the return is observed. Exits roll backward, so windows never overlap."""
    p = prices()
    calendar = market_calendar(p, minimum_symbols=2)
    formation = select_statements(panel(), [date(2022, 3, 31), date(2022, 6, 30), date(2022, 9, 30)], 365)
    plain = build_returns(formation, p, calendar)[0]
    rolled, renames = build_returns(formation, p, calendar, roll=3)
    a3 = rolled.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 9, 30))).row(0, named=True)
    assert a3["entry"] == date(2022, 10, 4) and a3["entry_roll_sessions"] == 1 and a3["return_status"] == "observed"
    assert a3["return_yahoo_adj"] == pytest.approx(a3["exit_adjusted"] / a3["entry_adjusted"] - 1, rel=1e-12)
    same = rolled.filter(pl.col("entry_roll_sessions") == 0).drop("entry_roll_sessions", "exit_roll_sessions")
    assert same.sort(KEY).equals(plain.join(same.select(KEY), on=KEY, how="semi").sort(KEY).select(same.columns))
    assert renames["entry_roll_sessions"] == "entry_roll_sessions_3m"
    # an untraded exit moves backward: the last traded session before the exit, after the entry
    gap = p.with_columns(pl.when((pl.col("provider_symbol") == "AAA3.SA") & (pl.col("date") == date(2022, 6, 30))).then(0).otherwise(pl.col("volume")).alias("volume"))
    back = build_returns(formation, gap, market_calendar(gap, 2), roll=3)[0]
    a1 = back.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 3, 31))).row(0, named=True)
    assert a1["exit"] == date(2022, 6, 29) and a1["exit_roll_sessions"] == 1 and a1["return_status"] == "observed"
    tight = build_returns(formation, p, calendar, roll=0)[0]
    assert tight.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 9, 30)))["return_status"][0] == "observed_without_volume_at_endpoint"


def test_window_with_a_reviewed_correction_keeps_its_scheduled_endpoints():
    """v15 endpoint_roll_sessions with a reviewed return correction: the correction was priced on the scheduled sessions and checks its
    own entry and exit dates, so that window is not rolled (the other windows still are)."""
    p = prices()
    calendar = market_calendar(p, minimum_symbols=2)
    formation = select_statements(panel(), [date(2022, 3, 31), date(2022, 6, 30), date(2022, 9, 30)], 365)
    fixed = pl.DataFrame({"company_id": ["A"], "formation_date": [date(2022, 9, 30)]})
    kept = build_returns(formation, p, calendar, roll=3, fixed=fixed)[0]
    rolled = build_returns(formation, p, calendar, roll=3)[0]
    a3 = kept.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 9, 30))).row(0, named=True)
    assert a3["entry"] == date(2022, 10, 3) and a3["entry_roll_sessions"] == 0 and a3["return_status"] == "observed_without_volume_at_endpoint"
    other = pl.col("formation_date") != date(2022, 9, 30)
    assert kept.filter(other).sort(KEY).equals(rolled.filter(other).sort(KEY))


def test_a_b3_correction_measured_on_the_rolled_dates_keeps_the_roll():
    """Decision of 24/12/2026 ("B3, nas datas roladas"): the correction of the B3 series carries the dates the source formation rolled to; the window
    keeps them. Any other type, or a correction on the scheduled sessions, holds the scheduled ones, and dates that are neither still stop the run."""
    p = prices()
    calendar = market_calendar(p, minimum_symbols=2)
    formation = select_statements(panel(), [date(2022, 3, 31), date(2022, 6, 30), date(2022, 9, 30)], 365)
    at = (pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 9, 30))
    rolled = build_returns(formation, p, calendar, roll=3)[0]
    exit_ = rolled.filter(at)["exit"][0]
    fixed = lambda entry, kind: pl.DataFrame({"company_id": ["A"], "formation_date": [date(2022, 9, 30)], "entry": [entry], "exit": [exit_], "correction_type": [kind]})
    window = lambda entry, kind="b3_series": build_returns(formation, p, calendar, roll=3, fixed=fixed(entry, kind))[0]
    assert window(date(2022, 10, 4)).sort(KEY).equals(rolled.sort(KEY))
    assert window(date(2022, 10, 3)).filter(at)["entry"][0] == date(2022, 10, 3)
    assert window(date(2022, 10, 4), "documental").filter(at)["entry"][0] == date(2022, 10, 3)
    correction = lambda entry: fixed(entry, "b3_series").with_columns(
        provider_symbol=pl.lit("AAA3.SA"), entry_adjusted=pl.lit(10.0), exit_adjusted=pl.lit(11.0), entry_volume=pl.lit(1.0), exit_volume=pl.lit(1.0),
        entry_segment=pl.lit(0), exit_segment=pl.lit(0), evidence=pl.lit("série B3"))
    done = apply_return_corrections(window(date(2022, 10, 4)), correction(date(2022, 10, 4))).filter(at).row(0, named=True)
    assert done["entry"] == date(2022, 10, 4) and done["entry_roll_sessions"] == 1 and done["return_yahoo_adj"] == pytest.approx(0.1)
    with pytest.raises(ValueError, match="datas de entrada e saída"):
        apply_return_corrections(window(date(2022, 10, 5)), correction(date(2022, 10, 5)))
