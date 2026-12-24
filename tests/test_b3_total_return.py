"""B3 total-return series: event parsing, share ratios, binding to bars, adjusted close, breaks, calendar fill."""
from datetime import date, timedelta
import math

import polars as pl
import pytest

from marketdata.services.b3_total_return import (REPEAT_KEY, STOCK_ACT, bind_events, cash_events, ex_marks, fill_calendar, stock_events, total_return,
                                                    fewer_records, union_records)

C = "BR_CVM_000001"


def cash(rows):
    base = dict(company_id=C, typeStock="ON", corporateAction="DIVIDENDO", quotedPerShares="1", dateApproval="01/03/2020")
    return cash_events([{**base, **r} for r in rows])


def stock(rows):
    base = dict(company_id=C, isinCode="BRXXXXACNOR1", approvedOn="01/03/2020", assetIssued="BRXXXXACNOR1")
    return stock_events([{**base, **r} for r in rows])


def bars(closes, start=date(2020, 3, 2), **extra):
    days = [start + timedelta(days=i) for i in range(len(closes))]
    frame = pl.DataFrame({"provider_symbol": "XXXX3.B3", "date": days, "close": closes, "company_id": C, "share_type": "ON",
                          "isin": "BRXXXXACNOR1", "volume": 100})
    return frame.with_columns(*[pl.Series(k, v) for k, v in extra.items()])


EMPTY_STOCK = stock([dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="01/01/2000")])
EMPTY_CASH = cash([dict(valueCash="0,1", lastDatePriorEx="01/01/2000")])


def test_cash_value_is_per_quoted_lot_and_exact_repeats_count_once():
    c = cash([dict(valueCash="1.250,5", lastDatePriorEx="03/03/2020", quotedPerShares="1000"),
              dict(valueCash="0,5", lastDatePriorEx="04/03/2020"), dict(valueCash="0,5", lastDatePriorEx="04/03/2020")])
    assert c["value_per_share"].to_list() == pytest.approx([1.2505, 0.5])
    assert c["source_repeats"].to_list() == [1, 2]


def repeats(rows):
    base = dict(company_id=C, typeStock="ON", corporateAction="DIVIDENDO", quotedPerShares="1", dateApproval="01/03/2020")
    return pl.DataFrame([{**base, **r} for r in rows])


def test_equal_installments_add_only_with_proof():
    day = lambda d, n, **k: [dict(valueCash="0,5", lastDatePriorEx=f"0{d}/03/2020", **k)] * n
    records = repeats(day(3, 2) + day(4, 2) + day(5, 2) + day(6, 3) + day(7, 1) + day(8, 2))
    proof = [(3, 2, 2, "yahoo"), (4, 2, 1, "documento"), (5, 2, 1, "yahoo_uma"), (6, 2, 2, "yahoo")]
    table = pl.DataFrame([{**repeats(day(d, 1)).row(0, named=True), "n": str(n), "conta": str(k), "prova": p} for d, n, k, p in proof])
    c = cash_events(records, table.select(REPEAT_KEY + ["n", "conta", "prova"]))
    # two installments; one payment proven; only Yahoo shows one, to be read; the source repeats it another number of times; a single record; a repeat the table does not have
    assert c["value_per_share"].to_list() == pytest.approx([1.0, 0.5, 0.5, 0.5, 0.5, 0.5])
    assert c["repeat_pending"].to_list() == [False, False, True, True, False, True]
    assert cash_events(records)["value_per_share"].to_list() == [0.5] * 6
    with pytest.raises(ValueError, match="outside"):
        cash_events(records, table.with_columns(pl.lit("3").alias("conta")))


def test_a_company_with_two_codes_does_not_repeat_its_events():
    one = repeats([dict(valueCash="0,5", lastDatePriorEx="03/03/2020")] * 2)
    both = pl.concat([one.with_columns(pl.lit(code).alias("code")) for code in ("AAAA", "BBBB")])
    assert cash_events(both, one.head(1).with_columns(n=2, conta=2, prova=pl.lit("yahoo")).select(REPEAT_KEY + ["n", "conta", "prova"]))["value_per_share"].to_list() == [1.0]


def test_the_newest_collection_wins_and_the_older_fills_what_it_lost():
    rec = lambda d, v: dict(code="AAAA", valueCash=v, lastDatePriorEx=f"0{d}/03/2020")
    old, new = repeats([rec(3, "0,5"), rec(4, "0,2"), rec(5, "0,7")]), repeats([rec(3, "0,5"), rec(3, "0,5"), rec(4, "0,21")])
    u = union_records(old, new).sort("lastDatePriorEx", "valueCash")
    assert u.select("lastDatePriorEx", "valueCash").rows() == [("03/03/2020", "0,5"), ("03/03/2020", "0,5"), ("04/03/2020", "0,21"), ("05/03/2020", "0,7")]
    assert fewer_records(old, new).is_empty() and fewer_records(new, old).select("lastDatePriorEx", "len", "len_before").rows() == [("03/03/2020", 1, 2)]
    group = lambda isin: pl.DataFrame([dict(code="AAAA", isinCode=isin, label="GRUPAMENTO", factor="0,25", lastDatePrior="29/05/2024", approvedOn="29/04/2024", assetIssued=isin)])
    assert union_records(group("X"), group("Y"), act=STOCK_ACT)["isinCode"].to_list() == ["Y", "X"]


def test_unknown_cash_action_is_an_error():
    with pytest.raises(ValueError, match="Unknown cash action"):
        cash([dict(corporateAction="BONUS", valueCash="1", lastDatePriorEx="03/03/2020")])


def test_share_ratio_rules_and_breaking_labels():
    s = stock([dict(label="DESDOBRAMENTO", factor="400,0", lastDatePrior="03/03/2020"),
               dict(label="BONIFICACAO", factor="10,0", lastDatePrior="04/03/2020"),
               dict(label="GRUPAMENTO", factor="0,1", lastDatePrior="05/03/2020"),
               dict(label="CIS RED CAP", factor="12,5", lastDatePrior="06/03/2020")]).sort("com_date")
    assert s["share_ratio"].to_list()[:3] == pytest.approx([5.0, 1.1, 0.1]) and s["share_ratio"][3] is None
    assert s["breaks_series"].to_list() == [False, False, False, True]


def test_event_binds_to_first_bar_after_com_date_and_ignores_out_of_span():
    b = bars([10.0, 10.0, 9.0, 9.0])
    c = cash([dict(valueCash="1,0", lastDatePriorEx="03/03/2020"), dict(valueCash="1,0", lastDatePriorEx="01/03/2020"),
              dict(valueCash="1,0", lastDatePriorEx="10/03/2020")])
    bound = bind_events(b, c, EMPTY_STOCK)
    assert bound.select("date", "bar").rows() == [(date(2020, 3, 4), 2)]


def test_cash_and_split_follow_yahoo_convention_and_anchor_last_close():
    # Day 3: dividend 1 on a 10 close (ex price 9 -> flat); day 4: 2-for-1 split (price halves -> flat).
    b = bars([10.0, 10.0, 9.0, 4.5, 4.95])
    c = cash([dict(valueCash="1,0", lastDatePriorEx="03/03/2020")])
    s = stock([dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="04/03/2020")])
    out, _ = total_return(b, c, s)
    adj = out["adjusted_close"].to_list()
    assert adj[-1] == pytest.approx(4.95)
    gross = [adj[i] / adj[i - 1] for i in range(1, len(adj))]
    assert gross == pytest.approx([1.0, 9.0 / (10.0 - 1.0), 4.5 * 2 / 9.0, 4.95 / 4.5])
    assert out["adjustment_segment"].to_list() == [0] * 5


def test_canonical_cash_formula_counts_the_cash_received_on_the_ex_day():
    # Decision of 08/12/2026 (B4): (P + D) / P_previous instead of P / (P_previous - D). A 30% dividend on a 10 close, ex price 8:
    # reinvest gives 8 / 7 = 14.3%, canonical (8 + 3) / 10 = 10%.
    b = bars([10.0, 10.0, 8.0, 8.8])
    c = cash([dict(valueCash="3,0", lastDatePriorEx="03/03/2020")])
    s = stock([dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="04/03/2020")])
    old, _ = total_return(b, c, EMPTY_STOCK)
    new, _ = total_return(b, c, EMPTY_STOCK, cash_formula="canonical")
    ratio = lambda out: [out["adjusted_close"][i] / out["adjusted_close"][i - 1] for i in range(1, out.height)]
    assert ratio(old) == pytest.approx([1.0, 8.0 / 7.0, 1.1])
    assert ratio(new) == pytest.approx([1.0, 11.0 / 10.0, 1.1])
    assert new["adjusted_close"][-1] == pytest.approx(8.8)
    # With a split on the same bar the cash is per old share, added to the new shares' value.
    split, _ = total_return(bars([10.0, 10.0, 4.0]), cash([dict(valueCash="1,0", lastDatePriorEx="03/03/2020")]),
                            s.with_columns(pl.lit(date(2020, 3, 3)).alias("com_date")), cash_formula="canonical")
    assert split["adjusted_close"][2] / split["adjusted_close"][1] == pytest.approx((4.0 * 2 + 1.0) / 10.0)
    with pytest.raises(ValueError, match="cash_formula"):
        total_return(b, c, EMPTY_STOCK, cash_formula="other")


def test_breaking_event_opens_segment_and_anchors_each_segment():
    b = bars([10.0, 11.0, 5.0, 6.0])
    s = stock([dict(label="CIS RED CAP", factor="50,0", lastDatePrior="03/03/2020")])
    out, _ = total_return(b, EMPTY_CASH, s)
    assert out["adjustment_segment"].to_list() == [0, 0, 1, 1]
    assert out["break_reason"].to_list()[2] == "recorded_event_without_ratio"
    assert out["adjusted_close"].to_list() == pytest.approx([10.0, 11.0, 5.0, 6.0])


def test_cash_not_below_previous_close_breaks():
    out, _ = total_return(bars([1.0, 1.0, 0.5]), cash([dict(valueCash="1,0", lastDatePriorEx="03/03/2020")]), EMPTY_STOCK)
    assert out["break_reason"].to_list() == [None, None, "cash_not_below_previous_close"]


def test_ex_marks_letters():
    s = pl.DataFrame({"s": ["ON EDJ NM", "PN N1", "ON EB", "UNT ES N2", "ON ENERGIA", "PN *ES"]})
    assert s.select(ex_marks(pl.col("s")))["s"].to_list() == ["DJ", "", "B", "S", "", "S"]


def test_marker_rules_break_unrecorded_stock_events_and_subscriptions_only():
    # Bar 1: bonus marker without recorded stock event; bar 2: recorded split with G marker (applied);
    # bar 3: subscription; bar 4: dividend marker without a recorded dividend (amount unknown: break); bar 5: same marker, no change.
    b = bars([10.0, 5.0, 2.5, 2.4, 2.3, 2.3], source_ticker=["XXXX3"] * 6, dist_number=[100, 101, 102, 103, 104, 104],
             share_spec=["ON NM", "ON EB NM", "ON EG NM", "ON ES NM", "ON ED NM", "ON ED NM"])
    s = stock([dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="03/03/2020")])
    out, _ = total_return(b, EMPTY_CASH, s, marker_breaks=True)
    assert out["break_reason"].to_list() == [None, "unrecorded_stock_event", None, "spinoff_or_subscription", "unrecorded_cash_event", None]
    assert out["adjustment_segment"].to_list() == [0, 1, 1, 2, 3, 3]
    assert out["adjusted_close"][2] / out["adjusted_close"][1] == pytest.approx(1.0)


def test_lineage_junction_breaks_only_on_large_jump():
    b = bars([10.0, 10.2, 2.0, 2.1, 2.2], source_ticker=["OLD3", "NEW3", "NEW3", "NEW3", "TOP3"], dist_number=[1, 1, 1, 1, 1],
             share_spec=["ON"] * 5)
    out, _ = total_return(b, EMPTY_CASH, EMPTY_STOCK, junction_break_log=0.3)
    assert out["break_reason"].to_list() == [None, None, None, None, None]
    b = b.with_columns(pl.Series("source_ticker", ["OLD3", "OLD3", "NEW3", "NEW3", "NEW3"]))
    out, _ = total_return(b, EMPTY_CASH, EMPTY_STOCK, junction_break_log=0.3)
    assert out["break_reason"].to_list() == [None, None, "lineage_exchange", None, None]
    assert math.isclose(out["adjusted_close"][0], 10.2 * (10.0 / 10.2) * 1.0)


def test_fill_calendar_repeats_prices_with_zero_volume_inside_span_only():
    s = pl.DataFrame({"provider_symbol": ["A.B3", "A.B3"], "date": [date(2020, 1, 2), date(2020, 1, 6)], "close": [1.0, 2.0],
                      "adjusted_close": [0.5, 1.0], "adjustment_segment": [0, 0], "volume": [10, 20], "cash_per_share": [0.0, 0.1]})
    cal = pl.DataFrame({"date": [date(2020, 1, 1), date(2020, 1, 2), date(2020, 1, 3), date(2020, 1, 6), date(2020, 1, 7)]})
    out = fill_calendar(s, cal)
    assert out["date"].to_list() == [date(2020, 1, 2), date(2020, 1, 3), date(2020, 1, 6)]
    assert out["volume"].to_list() == [10, 0, 20] and out["adjusted_close"].to_list() == [0.5, 0.5, 1.0]
    assert out["cash_per_share"].to_list() == [0.0, None, 0.1] and out["observed_bar"].to_list() == [True, False, True]


def test_fill_calendar_bars_outside_calendar_raise_or_drop():
    s = pl.DataFrame({"provider_symbol": ["A.B3"] * 3, "date": [date(2020, 1, 2), date(2020, 1, 3), date(2020, 1, 6)], "close": [1.0, 1.5, 2.0],
                      "adjusted_close": [1.0, 1.5, 2.0], "volume": [1, 1, 1]})
    cal = pl.DataFrame({"date": [date(2020, 1, 2), date(2020, 1, 6)]})
    with pytest.raises(ValueError, match="outside the market calendar"):
        fill_calendar(s, cal)
    assert fill_calendar(s, cal, outside="drop")["close"].to_list() == [1.0, 2.0]


def test_fill_calendar_series_starting_off_calendar_starts_at_first_kept_bar():
    s = pl.DataFrame({"provider_symbol": ["A.B3"] * 3, "date": [date(2022, 1, 9), date(2022, 1, 12), date(2022, 1, 14)],
                      "close": [1.0, 2.0, 3.0], "adjusted_close": [1.0, 2.0, 3.0], "price_source": "b3", "adjustment_segment": 0, "volume": [1, 1, 1]})
    cal = pl.DataFrame({"date": [date(2022, 1, d) for d in (10, 11, 12, 13, 14)]})
    out = fill_calendar(s, cal, outside="drop")
    assert out["date"].to_list() == [date(2022, 1, 12), date(2022, 1, 13), date(2022, 1, 14)]
    assert out["price_source"].null_count() == 0 and out["volume"].to_list() == [1, 0, 1]


def test_same_com_date_events_compound_and_other_security_bonus_breaks():
    s = stock([dict(label="DESDOBRAMENTO", factor="900,0", lastDatePrior="03/03/2020"),
               dict(label="GRUPAMENTO", factor="0,01", lastDatePrior="03/03/2020"),
               dict(label="BONIFICACAO", factor="10,0", lastDatePrior="04/03/2020", assetIssued="BRXXXXACNPC1")])
    out, _ = total_return(bars([10.0, 10.0, 100.0, 100.0]), EMPTY_CASH, s)
    assert out["share_ratio"].to_list()[2] == pytest.approx(0.1) and out["break_reason"].to_list()[2] is None
    assert out["adjusted_close"][2] / out["adjusted_close"][1] == pytest.approx(1.0)
    assert out["break_reason"].to_list()[3] == "recorded_event_without_ratio"


def test_cash_declared_after_split_on_same_bar_is_converted_to_old_shares():
    # Day 0 close 10; no trades until day 3. Split 2:1 (com day 1), then dividend 0.5 per new share (com day 2).
    b = bars([10.0, 4.5]).with_columns(pl.Series("date", [date(2020, 3, 2), date(2020, 3, 5)]))
    s = stock([dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="03/03/2020")])
    c = cash([dict(valueCash="0,5", lastDatePriorEx="04/03/2020")])
    out, bound = total_return(b, c, s)
    assert bound.filter(pl.col("kind") == "cash")["value_per_old_share"].to_list() == pytest.approx([1.0])
    assert out["adjusted_close"][1] / out["adjusted_close"][0] == pytest.approx(4.5 * 2 / (10.0 - 1.0))


def test_ratio_mark_on_the_bar_after_the_distribution_change_breaks():
    b = bars([4.0, 0.77, 0.78, 0.79], source_ticker=["XXXX4"] * 4, dist_number=[103, 104, 104, 105],
             share_spec=["PN", "PN ERJ", "PN EBJ", "PN ED"])
    out, _ = total_return(b, EMPTY_CASH, EMPTY_STOCK, marker_breaks=True)
    assert out["break_reason"].to_list() == [None, "unrecorded_stock_event", None, "unrecorded_cash_event"]


def test_cash_mark_with_recorded_cash_does_not_break():
    b = bars([10.0, 9.0, 9.1], source_ticker=["XXXX3"] * 3, dist_number=[1, 2, 2], share_spec=["ON", "ON ED", "ON ED"])
    out, _ = total_return(b, cash([dict(valueCash="1,0", lastDatePriorEx="02/03/2020")]), EMPTY_STOCK, marker_breaks=True)
    assert out["break_reason"].to_list() == [None, None, None] and out["cash_per_share"].to_list()[1] == pytest.approx(1.0)


def test_cash_mark_carried_from_an_earlier_dividend_does_not_break_at_a_bonus():
    # Bar 1: recorded dividend; bar 3: bonus, with the D of bar 1 still on the paper; bar 5: split with a new J, which nobody recorded.
    b = bars([10.0, 9.0, 9.0, 4.5, 4.5, 2.25], source_ticker=["XXXX3"] * 6, dist_number=[1, 2, 2, 3, 3, 4],
             share_spec=["ON", "ON ED", "ON ED", "ON EDB", "ON EDB", "ON EDJB"])
    c = cash([dict(valueCash="1,0", lastDatePriorEx="02/03/2020")])
    s = stock([dict(label="BONIFICACAO", factor="100,0", lastDatePrior="04/03/2020"), dict(label="DESDOBRAMENTO", factor="100,0", lastDatePrior="06/03/2020")])
    old, _ = total_return(b, c, s, marker_breaks=True)
    new, _ = total_return(b, c, s, marker_breaks=True, carried_marks=True)
    assert old["break_reason"].to_list() == [None, None, None, "unrecorded_cash_event", None, "unrecorded_cash_event"]
    assert new["break_reason"].to_list() == [None, None, None, None, None, "unrecorded_cash_event"]
    # a new distribution number with the same letter and no ratio event is another dividend: it still breaks
    b = bars([10.0, 9.0, 8.0], source_ticker=["XXXX3"] * 3, dist_number=[1, 2, 3], share_spec=["ON", "ON ED", "ON ED"])
    out, _ = total_return(b, c, EMPTY_STOCK, marker_breaks=True, carried_marks=True)
    assert out["break_reason"].to_list() == [None, None, "unrecorded_cash_event"]


def test_spinoff_letter_carried_does_not_break_again_at_a_recorded_dividend():
    # Bar 1: spin-off; bar 2: recorded dividend, with the C still on the paper; bar 4: a new number with the same C and no recorded event.
    b = bars([10.0, 8.0, 7.0, 7.0, 6.0], source_ticker=["XXXX3"] * 5, dist_number=[1, 2, 3, 3, 4], share_spec=["ON", "ON EC", "ON EDC", "ON EDC", "ON EDC"])
    c = cash([dict(valueCash="1,0", lastDatePriorEx="03/03/2020")])
    old, _ = total_return(b, c, EMPTY_STOCK, marker_breaks=True)
    new, _ = total_return(b, c, EMPTY_STOCK, marker_breaks=True, carried_marks=True)
    spin = "spinoff_or_subscription"
    assert old["break_reason"].to_list() == [None, spin, spin, None, spin]
    assert new["break_reason"].to_list() == [None, spin, None, None, spin]
    # the number that rises by two holds another event besides the recorded one
    b = bars([10.0, 8.0, 7.0, 7.0], source_ticker=["XXXX3"] * 4, dist_number=[1, 2, 4, 4], share_spec=["ON", "ON EC", "ON EDC", "ON EDC"])
    out, _ = total_return(b, c, EMPTY_STOCK, marker_breaks=True, carried_marks=True)
    assert out["break_reason"].to_list() == [None, spin, spin, None]
    # a letter that was not there the day before is another spin-off or subscription, recorded dividend or not
    b = bars([10.0, 8.0, 7.0], source_ticker=["XXXX3"] * 3, dist_number=[1, 2, 3], share_spec=["ON", "ON EC", "ON EDCS"])
    out, _ = total_return(b, c, EMPTY_STOCK, marker_breaks=True, carried_marks=True)
    assert out["break_reason"].to_list() == [None, spin, spin]
