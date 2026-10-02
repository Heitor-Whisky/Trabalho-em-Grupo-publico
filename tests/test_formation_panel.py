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
