"""v12.2: return corrections and B3 monthly returns propagated to momentum and betas (market_signals event_corrections)."""
from datetime import date

import polars as pl
import pytest

from marketdata.services import market_signals as ms
from tests.test_market_signals import CAP, factors, prices_from

FD = date(2020, 6, 30)


def with_window(entry, exit, kind, original, corrected):
    """Formation rows: the formation itself (2020-06-30) and an earlier window of the same symbol with a correction."""
    rows = [{"company_id": "A", "formation_date": FD, "provider_symbol": "AAAA3.SA", "occurrence_start": "2015-01-02", "entry_3m": date(2020, 7, 1),
             "exit_3m": date(2020, 9, 30), "return_yahoo_adj_3m": 0.05, "return_original_3m": 0.05, "return_correction_type_3m": None},
            {"company_id": "A", "formation_date": date(2019, 12, 31), "provider_symbol": "AAAA3.SA", "occurrence_start": "2015-01-02", "entry_3m": entry,
             "exit_3m": exit, "return_yahoo_adj_3m": corrected, "return_original_3m": original, "return_correction_type_3m": kind}]
    return pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "occurrence_start": pl.String,
                                      "entry_3m": pl.Date, "exit_3m": pl.Date, "return_yahoo_adj_3m": pl.Float64, "return_original_3m": pl.Float64,
                                      "return_correction_type_3m": pl.String})


def jump(p, day, factor):
    """An artificial provider jump: every bar from ``day`` on multiplied by ``factor`` (like the Yahoo spin-off artifact)."""
    return p.with_columns(pl.when(pl.col("date") >= day).then(pl.col("adjusted_close") * factor).otherwise(pl.col("adjusted_close")).alias("adjusted_close"))


def test_without_the_option_nothing_changes(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.2)
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", 1.0, 0.0)
    plain = ms.add_market_signals(frame, p, f, CAP)
    assert "signal_adjusted" not in plain.columns


def test_restricted_window_leaves_beta_and_momentum_takes_k(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 2, 14), 3.0)  # provider error inside the window 2020-01-02..2020-03-31
    w0 = true.filter(pl.col("date") == date(2020, 1, 2))["adjusted_close"][0]
    w1 = true.filter(pl.col("date") == date(2020, 3, 31))["adjusted_close"][0]
    corrected = w1 / w0 - 1
    original = 3.0 * (1 + corrected) - 1
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", original, corrected)
    opts = {"event_corrections": {"divergence": 0.05, "material_log": 0.01}}
    out = ms.add_market_signals(frame, p, f, CAP, opts).filter(pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["beta_months_excluded"] == 3 and out["beta_months"] == 57
    assert out["beta_capm"] == pytest.approx(1.2, abs=0.02)
    assert out["mom_adjustment"] == "janela_corrigida"
    assert out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)
    assert out["signal_adjusted"]


def test_window_cut_by_the_momentum_span_makes_momentum_null(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.0)
    frame = with_window(date(2020, 4, 1), date(2020, 6, 30), "suspend", 0.4, None)  # suspended, overlaps the end of the span (May 2020)
    out = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["mom_12_1"] is None and out["mom_adjustment"] == "restrito"


def test_divergent_month_takes_the_b3_return(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.1)
    p = jump(true, date(2019, 10, 15), 1.5)  # provider error with no correction; the B3 series is right
    b3 = true.with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    frame = with_window(date(2018, 1, 2), date(2018, 3, 29), "documental", 0.1, 0.1)  # immaterial window (k = 1)
    out = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}, reference=b3).filter(pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["beta_months_replaced"] == 1 and out["beta_months_excluded"] == 0
    assert out["beta_capm"] == pytest.approx(ref["beta_capm"], abs=1e-9)
    assert out["mom_adjustment"] == "b3_mensal" and out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)


def test_documental_window_is_restricted_even_when_the_b3_series_is_comparable(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 2, 14), 3.0)
    b3 = true.with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    w0 = true.filter(pl.col("date") == date(2020, 1, 2))["adjusted_close"][0]
    w1 = true.filter(pl.col("date") == date(2020, 3, 31))["adjusted_close"][0]
    corrected = w1 / w0 - 1
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", 3.0 * (1 + corrected) - 1, corrected)
    out = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}, reference=b3).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["beta_months_excluded"] == 3 and out["mom_adjustment"] == "janela_corrigida"


def test_b3_series_window_is_rebuilt_from_the_b3_months(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 2, 14), 3.0)
    b3 = true.with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    w0 = true.filter(pl.col("date") == date(2020, 1, 2))["adjusted_close"][0]
    w1 = true.filter(pl.col("date") == date(2020, 3, 31))["adjusted_close"][0]
    corrected = w1 / w0 - 1
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "b3_series", 3.0 * (1 + corrected) - 1, corrected)
    out = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}, reference=b3).filter(pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["beta_months_excluded"] == 0 and out["beta_months_replaced"] >= 3
    assert out["beta_capm"] == pytest.approx(ref["beta_capm"], abs=1e-9) and out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)


def test_b3_provider_window_takes_k_from_its_own_series(tmp_path):
    """v12.3 provider_return_from_series: a .B3 symbol is its own provider, so its corrected window has no provider return; k comes from
    the symbol's bars at the window's two dates, and momentum is adjusted instead of null."""
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2).with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    p = jump(true, date(2020, 2, 14), 3.0)  # the series misses a documented event inside the window
    w0 = true.filter(pl.col("date") == date(2020, 1, 2))["adjusted_close"][0]
    w1 = true.filter(pl.col("date") == date(2020, 3, 31))["adjusted_close"][0]
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", None, w1 / w0 - 1).with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    old = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {"provider_return_from_series": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["mom_12_1"] is None and old["mom_adjustment"] == "restrito"
    assert new["mom_adjustment"] == "janela_corrigida" and new["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)
    assert new["beta_months_excluded"] == 3 and new["beta_capm"] == old["beta_capm"]
    w = ms.correction_windows(frame, 0.01, p).row(0, named=True)
    assert w["w_k_source"] == "serie_do_papel" and w["w_k"] == pytest.approx(1 / 3.0, rel=1e-9)


def test_window_still_open_at_the_formation_is_not_used_with_known_at_formation(tmp_path):
    """v12.4 known_at_formation: a corrected window whose exit is after the formation date is not known at that formation, so it
    neither excludes months from the beta nor restricts the momentum; windows already closed are still used."""
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.0)
    frame = with_window(date(2020, 4, 1), date(2020, 7, 2), "suspend", 0.4, None)  # exit 02/07/2020, after the 30/06/2020 formation
    old = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {"known_at_formation": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["mom_12_1"] is None and old["mom_adjustment"] == "restrito" and old["beta_months_excluded"] > 0
    assert new["mom_12_1"] is not None and new["mom_adjustment"] is None and new["beta_months_excluded"] == 0
    closed = with_window(date(2020, 4, 1), date(2020, 6, 30), "suspend", 0.4, None)  # exit on the formation date: known
    kept = ms.add_market_signals(closed, p, f, CAP, {"event_corrections": {"known_at_formation": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert kept["mom_12_1"] is None and kept["mom_adjustment"] == "restrito"


def test_predecessor_months_enter_the_successor_beta_only_with_signal_successions(tmp_path):
    """v12.4 signal_successions: a successor listed in 2019 has fewer than 24 own months at 06/2020; with the documented succession its
    predecessor's monthly returns before the succession fill the beta series (beta_months_predecessor), and momentum is unchanged."""
    f = factors(tmp_path / "f.csv")
    full = prices_from(f, beta=1.2)
    d = date(2019, 1, 15)
    pred = full.filter(pl.col("date") < d).with_columns(pl.lit("AAAA4.B3").alias("provider_symbol"))
    succ = full.filter(pl.col("date") >= d)
    frame = with_window(date(2018, 1, 2), date(2018, 3, 29), "documental", 0.1, 0.1).with_columns(pl.lit("2015-01-02").alias("occurrence_start"))
    p = pl.concat([pred, succ])
    s = pl.DataFrame({"provider_symbol": ["AAAA3.SA"], "predecessor_symbol": ["AAAA4.B3"], "succession_date": ["2019-01-15"]})
    plain = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    spliced = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}, "signal_successions": True}, successions=s).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert plain["beta_capm"] is None and plain["beta_months"] < 24
    assert spliced["beta_months_predecessor"] > 0 and spliced["beta_months"] >= 24 and spliced["beta_capm"] == pytest.approx(1.2, abs=0.05)
    assert spliced["mom_12_1"] == plain["mom_12_1"]


def evidence_window(entry, exit, kind, original, corrected, evidence, window_formation=date(2019, 12, 31)):
    return with_window(entry, exit, kind, original, corrected).with_columns(
        pl.when(pl.col("formation_date") == FD).then(None).otherwise(pl.lit(evidence)).alias("return_correction_evidence_3m"),
        pl.when(pl.col("formation_date") == FD).then(pl.col("formation_date")).otherwise(pl.lit(window_formation)).alias("formation_date"))


def test_event_dates_reads_iso_brazilian_and_yearless_dates_inside_the_window():
    text = "Aviso de 20/12/2012: JCP; ex em 02/01/2013; data com 2012-12-28; bonificação com ex em 27/12; 12,85 %"
    assert ms.event_dates(text, date(2012, 10, 1), date(2013, 1, 2)) == [date(2012, 12, 20), date(2012, 12, 27), date(2012, 12, 28), date(2013, 1, 2)]
    assert ms.event_dates(None, date(2012, 10, 1), date(2013, 1, 2)) == []


def test_window_cut_at_the_span_start_with_its_event_before_the_span_is_ignored(tmp_path):
    """v15 event_dates_in_span (A1 of the v14.1 review): the window of a formation one year earlier reaches the momentum span only by
    its rolled exit session; its event (ex-date) is before the span start, so the span's price ratio is untouched."""
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.0)
    # span of the 2020-06-30 formation: last bar of 2019-06 to last bar of 2020-05; the window ends on 2019-07-01
    frame = evidence_window(date(2019, 4, 1), date(2019, 7, 1), "documental", 0.4, 0.1, "desdobramento com ex em 02/05/2019",
                            window_formation=date(2019, 3, 31))
    old = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": {"event_dates_in_span": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, p, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["mom_12_1"] is None and old["mom_adjustment"] == "restrito"
    assert new["mom_adjustment"] == "evento_fora_do_periodo" and new["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-12)
    inside = evidence_window(date(2019, 4, 1), date(2019, 7, 1), "documental", 0.4, 0.1, "ex no pregão de saída, 01/07/2019",
                             window_formation=date(2019, 3, 31))
    kept = ms.add_market_signals(inside, p, f, CAP, {"event_corrections": {"event_dates_in_span": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert kept["mom_adjustment"] == "janela_corrigida"  # every event inside the span and k known: momentum takes k
    unknown = evidence_window(date(2019, 4, 1), date(2019, 7, 1), "suspend", 0.4, None, "", window_formation=date(2019, 3, 31))
    still = ms.add_market_signals(unknown, p, f, CAP, {"event_corrections": {"event_dates_in_span": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert still["mom_12_1"] is None and still["mom_adjustment"] == "restrito"  # no date in the evidence: unchanged


def test_previous_quarter_window_with_a_rolled_exit_is_known_at_the_formation(tmp_path):
    """v15 known_at_rolled_exit (A2): the previous quarter's window was due on the formation date and closed on the next session; it is
    known like a window that closed on the formation date itself, instead of being silently ignored."""
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 5, 15), 3.0)  # provider error inside the span, documented in the window
    frame = evidence_window(date(2020, 4, 1), date(2020, 7, 2), "documental", 3.0 * 1.05 - 1, 0.05, "evento com ex em 15/05/2020",
                            window_formation=date(2020, 3, 31))
    base = {"known_at_formation": True, "event_dates_in_span": True}
    ignored = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": base}).filter(pl.col("formation_date") == FD).row(0, named=True)
    known = ms.add_market_signals(frame, p, f, CAP, {"event_corrections": base | {"known_at_rolled_exit": True}}).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert ignored["mom_adjustment"] is None  # the window is not seen: momentum carries the provider error
    assert known["mom_adjustment"] == "janela_corrigida"
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert known["mom_12_1"] == pytest.approx((1 + ignored["mom_12_1"]) * (1.05 / (3.0 * 1.05)) - 1, rel=1e-12)
    assert abs(known["mom_12_1"] - ref["mom_12_1"]) < abs(ignored["mom_12_1"] - ref["mom_12_1"])


def test_listed_successor_uses_the_predecessor_up_to_the_succession_date(tmp_path):
    """v15 signal_successions_by_date (A3, PCAR4 -> PCAR3): the successor already traded thinly before the class unification; its own
    sparse months used to block the predecessor's months, so the beta had too few months. Up to the succession date the predecessor is
    the instrument, as in the liquidity alias."""
    f = factors(tmp_path / "f.csv")
    full = prices_from(f, beta=1.2)
    d = date(2019, 9, 16)
    pred = full.filter(pl.col("date") < d).with_columns(pl.lit("AAAA4.B3").alias("provider_symbol"))
    early = full.filter((pl.col("date") >= date(2016, 1, 1)) & (pl.col("date") < date(2016, 4, 1)))  # a short traded stretch long before
    succ = pl.concat([early, full.filter(pl.col("date") >= d)])
    frame = with_window(date(2018, 1, 2), date(2018, 3, 29), "documental", 0.1, 0.1).with_columns(pl.lit("2015-01-02").alias("occurrence_start"))
    p = pl.concat([pred, succ])
    s = pl.DataFrame({"provider_symbol": ["AAAA3.SA"], "predecessor_symbol": ["AAAA4.B3"], "succession_date": [d.isoformat()]})
    opts = {"event_corrections": {}, "signal_successions": True}
    old = ms.add_market_signals(frame, p, f, CAP, opts, successions=s).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, p, f, CAP, opts | {"signal_successions_by_date": True}, successions=s).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["beta_months"] < 24 and old["beta_capm"] is None
    assert new["beta_months"] >= 24 and new["beta_months_predecessor"] > old["beta_months_predecessor"]
    assert new["beta_capm"] == pytest.approx(1.2, abs=0.05)


def test_listed_successor_trading_before_the_succession_month_counts_that_month_once(tmp_path):
    """v15.5 (review of 28/10/2026, ELPL4 -> ELPL3 on 2017-11-27): the successor already traded in the month before the succession, so
    its own month across the succession date (previous bar before it) used to stay next to the predecessor's month of the succession:
    the same month twice (61 months with a maximum of 60) and a return bridged over the thin pre-succession trading. The successor's
    months whose previous bar is before the succession date leave the series."""
    f = factors(tmp_path / "f.csv")
    full = prices_from(f, beta=1.2)
    d = date(2019, 9, 16)
    pred = full.filter(pl.col("date") < d).with_columns(pl.lit("AAAA4.B3").alias("provider_symbol"))
    succ = full.filter(pl.col("date") >= date(2019, 8, 1))  # trades from the month before the succession
    frame = with_window(date(2018, 1, 2), date(2018, 3, 29), "documental", 0.1, 0.1).with_columns(pl.lit("2015-01-02").alias("occurrence_start"))
    s = pl.DataFrame({"provider_symbol": ["AAAA3.SA"], "predecessor_symbol": ["AAAA4.B3"], "succession_date": [d.isoformat()]})
    opts = {"event_corrections": {}, "signal_successions": True, "signal_successions_by_date": True}
    p = pl.concat([pred, succ])
    old = ms.add_market_signals(frame, p, f, CAP, opts, successions=s).filter(pl.col("formation_date") == FD).row(0, named=True)
    out = ms.add_market_signals(frame, p, f, CAP, opts | {"signal_successions_single_month": True}, successions=s).filter(
        pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, full, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["beta_months"] == ref["beta_months"] + 1  # v15 behavior, kept without the key: the succession month twice
    assert out["beta_months"] == ref["beta_months"] <= 60  # each month once, as with a single uninterrupted series
    assert out["beta_capm"] == pytest.approx(1.2, abs=0.05)
    monthly = ms.monthly_returns(ms.monthly_prices(p, ["AAAA3.SA", "AAAA4.B3"]))
    s = s.with_columns(pl.col("succession_date").str.to_date())  # as add_market_signals passes it
    r = ms.splice_successions(monthly, s, by_date=True, single_month=True).filter(pl.col("provider_symbol") == "AAAA3.SA")
    assert r["_i"].is_unique().all()
    assert not ms.splice_successions(monthly, s, by_date=True).filter(pl.col("provider_symbol") == "AAAA3.SA")["_i"].is_unique().all()


def test_previous_selection_months_fill_the_beta_after_a_class_switch(tmp_path):
    """v15 signal_previous_selection (B6, SAPR4 > SAPR3): the company switched its selected class in 2019; the new class's own months are
    too few at 06/2020, and the months before its occurrence start come from the class selected at the earlier formation."""
    from tests.test_market_signals import formation
    f = factors(tmp_path / "f.csv")
    full = prices_from(f, beta=1.2)
    d = date(2019, 9, 16)
    old_class = full.filter(pl.col("date") < d).with_columns(pl.lit("AAAA4.SA").alias("provider_symbol"))
    new_class = full.filter(pl.col("date") >= d)
    p = pl.concat([old_class, new_class])
    frame = pl.concat([formation(date(2018, 12, 31), symbol="AAAA4.SA"), formation(FD, start=d.isoformat())])
    plain = ms.add_market_signals(frame, p, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, p, f, CAP, {"signal_previous_selection": True}).filter(pl.col("formation_date") == FD).row(0, named=True)
    first = ms.add_market_signals(frame, p, f, CAP, {"signal_previous_selection": True}).filter(pl.col("formation_date") == date(2018, 12, 31)).row(0, named=True)
    assert plain["beta_capm"] is None and plain["beta_months"] < 24
    assert new["beta_months_previous_selection"] > 0 and new["beta_months"] >= 24 and new["beta_capm"] == pytest.approx(1.2, abs=0.05)
    assert new["mom_12_1"] == plain["mom_12_1"]  # momentum is unchanged
    assert first["beta_months_previous_selection"] == 0  # nothing selected before the first formation


def test_momentum_is_chained_across_a_break_covered_by_a_documented_window(tmp_path):
    """v15 chain_documented_segments (B7): an unrecorded event inside a documented corrected window splits the series into two adjustment
    segments, so the momentum was null; chained through the window's corrected return it equals the momentum of the true series."""
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.0)
    d = date(2020, 2, 14)
    broken = jump(prices_from(f, beta=1.0, segment_break=d), d, 0.5)  # an unadjusted event: new segment and a level jump
    px = lambda p, day: p.filter(pl.col("date") <= day)["adjusted_close"][-1]
    entry, exit = date(2020, 1, 2), date(2020, 3, 31)
    corrected = px(true, exit) / px(true, entry) - 1
    frame = with_window(entry, exit, "documental", px(broken, exit) / px(broken, entry) - 1, corrected)
    base = {"known_at_formation": True}
    old = ms.add_market_signals(frame, broken, f, CAP, {"event_corrections": base}).filter(pl.col("formation_date") == FD).row(0, named=True)
    new = ms.add_market_signals(frame, broken, f, CAP, {"event_corrections": base | {"chain_documented_segments": True}}).filter(
        pl.col("formation_date") == FD).row(0, named=True)
    ref = ms.add_market_signals(frame, true, f, CAP).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert old["mom_12_1"] is None
    assert new["mom_adjustment"] == "segmentos_encadeados" and new["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)
    susp = with_window(entry, exit, "suspend", None, None)
    kept = ms.add_market_signals(susp, broken, f, CAP, {"event_corrections": base | {"chain_documented_segments": True}}).filter(
        pl.col("formation_date") == FD).row(0, named=True)
    assert kept["mom_12_1"] is None  # a suspended window has no return to chain through


def test_chained_momentum_follows_the_occurrence_start_with_the_same_bar_rules(tmp_path):
    """v15.5 chain_same_bar_rules (review of 28/10/2026): the chained momentum uses the momentum's own rules, so a start bar before the
    instrument's occurrence start cannot be chained (before, chained_momentum ignored the occurrence start)."""
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.0)
    d = date(2020, 2, 14)
    broken = jump(prices_from(f, beta=1.0, segment_break=d), d, 0.5)
    px = lambda p, day: p.filter(pl.col("date") <= day)["adjusted_close"][-1]
    entry, exit = date(2020, 1, 2), date(2020, 3, 31)
    frame = with_window(entry, exit, "documental", px(broken, exit) / px(broken, entry) - 1, px(true, exit) / px(true, entry) - 1)
    late = frame.with_columns(pl.when(pl.col("formation_date") == FD).then(pl.lit("2019-07-15")).otherwise(pl.col("occurrence_start"))
                              .alias("occurrence_start"))  # the span starts at the last bar of 06/2019, before this occurrence
    base = {"known_at_formation": True, "chain_documented_segments": True}
    old = ms.chained_momentum(pl.DataFrame({"company_id": ["A"], "formation_date": [FD], "mom_12_1": [None], "mom_start_date": [None],
                                            "mom_end_date": [None], "mom_adjustment": [None]},
                                           schema={"company_id": pl.String, "formation_date": pl.Date, "mom_12_1": pl.Float64, "mom_start_date": pl.Date,
                                                   "mom_end_date": pl.Date, "mom_adjustment": pl.String}),
                              late, broken, ms.correction_windows(late))
    assert old["mom_adjustment"][0] == "segmentos_encadeados"  # v15: the occurrence start was not checked
    new = ms.add_market_signals(late, broken, f, CAP, {"event_corrections": base | {"chain_same_bar_rules": True}}).filter(
        pl.col("formation_date") == FD).row(0, named=True)
    assert new["mom_12_1"] is None and new["mom_adjustment"] != "segmentos_encadeados"
    same = ms.add_market_signals(frame, broken, f, CAP, {"event_corrections": base | {"chain_same_bar_rules": True}}).filter(
        pl.col("formation_date") == FD).row(0, named=True)
    assert same["mom_adjustment"] == "segmentos_encadeados"  # with the occurrence before the span nothing changes


# --- the B3 series in every complete month (decision of 24/12/2026) -------------------------------------------------------------------------------------

COMPLETE = {"event_corrections": {"b3_complete_months": True}}


def b3_of(p, break_at=None):
    """The B3 series of the prices ``p``, with a new adjustment segment from ``break_at`` on."""
    broken = (pl.col("date") >= break_at) if break_at else pl.lit(False)
    return p.with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"), broken.cast(pl.Int64).alias("adjustment_segment"))


def signals(frame, prices, f, options=None, reference=None):
    return ms.add_market_signals(frame, prices, f, CAP, options, reference=reference).filter(pl.col("formation_date") == FD).row(0, named=True)


QUIET = (date(2018, 1, 2), date(2018, 3, 29), "b3_series", 0.1, 0.1)  # an immaterial window outside the momentum span


def test_every_complete_month_takes_the_b3_return(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.1)
    p = jump(true, date(2019, 10, 15), 1.03)  # below the 5-point cut: the former rule keeps the provider
    ref = signals(with_window(*QUIET), true, f)
    old = signals(with_window(*QUIET), p, f, {"event_corrections": {}}, b3_of(true))
    new = signals(with_window(*QUIET), p, f, COMPLETE, b3_of(true))
    assert old["mom_12_1"] == pytest.approx((1 + ref["mom_12_1"]) * 1.03 - 1) and old["beta_months_replaced"] == 0
    assert new["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-12) and new["mom_adjustment"] == "b3_completo"
    assert new["beta_months_replaced"] == new["beta_months"] == 60 and new["beta_capm"] == pytest.approx(ref["beta_capm"], abs=1e-9)
    assert (new["mom_start_date"], new["mom_end_date"]) == (ref["mom_start_date"], ref["mom_end_date"])
    assert not new["signal_adjusted"]  # taking the B3 is the rule, not a correction


def test_a_wrong_month_end_of_the_provider_leaves_both_months(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.1)
    last = true.filter(pl.col("date") < date(2019, 11, 1))["date"].max()
    p = true.with_columns(pl.when(pl.col("date") == last).then(pl.col("adjusted_close") * 1.0515).otherwise(pl.col("adjusted_close")).alias("adjusted_close"))
    ref = signals(with_window(*QUIET), true, f)
    old = signals(with_window(*QUIET), p, f, {"event_corrections": {}}, b3_of(true))
    new = signals(with_window(*QUIET), p, f, COMPLETE, b3_of(true))
    assert abs(old["mom_12_1"] - ref["mom_12_1"]) > 0.04  # one of the two months was replaced, and the span kept the other error
    assert new["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-12)


def test_a_break_in_the_span_keeps_the_provider_only_in_its_month(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.1)
    p = jump(jump(true, date(2019, 10, 15), 1.03), date(2020, 2, 14), 1.02)  # the first error in a complete month, the second in the month of the break
    new = signals(with_window(*QUIET), p, f, COMPLETE, b3_of(true, date(2020, 2, 10)))
    ref = signals(with_window(*QUIET), true, f)
    assert new["mom_adjustment"] == "b3_mensal" and new["mom_12_1"] == pytest.approx((1 + ref["mom_12_1"]) * 1.02 - 1)
    assert new["beta_months"] == 60 and new["beta_months_replaced"] == 59


def test_a_corrected_window_inside_b3_months_does_not_enter_twice(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 2, 14), 3.0)
    close = lambda d: true.filter(pl.col("date") == d)["adjusted_close"][0]
    corrected = close(date(2020, 3, 31)) / close(date(2020, 1, 2)) - 1
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", 3.0 * (1 + corrected) - 1, corrected)
    ref = signals(frame, true, f)
    # the break outside the window: the span is not complete, the months of the window are
    out = signals(frame, p, f, COMPLETE, b3_of(true, date(2019, 9, 10)))
    assert out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9) and out["beta_months_excluded"] == 0
    # the break inside the window: February goes through the correction, whose k holds the whole window
    out = signals(frame, p, f, COMPLETE, b3_of(true, date(2020, 2, 14)))
    assert out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9) and out["mom_adjustment"] == "janela_corrigida"
    assert out["beta_months_excluded"] == 1 and out["beta_months"] == 59


def test_the_document_prevails_over_a_b3_series_that_missed_the_event(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = prices_from(f, beta=1.2)
    p = jump(true, date(2020, 2, 14), 1.2)  # both sources miss the event of the window
    close = lambda d: true.filter(pl.col("date") == d)["adjusted_close"][0]
    corrected = close(date(2020, 3, 31)) / close(date(2020, 1, 2)) - 1
    frame = with_window(date(2020, 1, 2), date(2020, 3, 31), "documental", 1.2 * (1 + corrected) - 1, corrected)
    out, ref = signals(frame, p, f, COMPLETE, b3_of(p)), signals(frame, true, f)
    assert out["mom_adjustment"] == "janela_corrigida" and out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-9)
    assert out["beta_months_excluded"] == 3 and out["beta_months"] == 57 and out["signal_adjusted"]


def test_a_symbol_that_only_has_the_b3_series_reads_the_reference(tmp_path):
    f = factors(tmp_path / "f.csv")
    true = b3_of(prices_from(f, beta=1.1))
    own = jump(true, date(2019, 10, 15), 1.004)  # the same bars in the former ex-day formula
    frame = with_window(*QUIET).with_columns(pl.lit("AAAA3.B3").alias("provider_symbol"))
    out, ref = signals(frame, own, f, COMPLETE, true), signals(frame, true, f)
    assert out["mom_12_1"] == pytest.approx(ref["mom_12_1"], rel=1e-12) and out["beta_capm"] == pytest.approx(ref["beta_capm"], abs=1e-12)


def test_the_option_needs_the_reference_series(tmp_path):
    f = factors(tmp_path / "f.csv")
    with pytest.raises(ValueError, match="signal_reference_series"):
        signals(with_window(*QUIET), prices_from(f, beta=1.0), f, COMPLETE)
