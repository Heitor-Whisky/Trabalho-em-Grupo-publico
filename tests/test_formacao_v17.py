"""v17, phase 1: market and formation items of the revision of 30/10/2026, each behind a new key that is off by default."""
from datetime import date
import inspect
import json
import math
from pathlib import Path

import polars as pl
from polars.testing import assert_frame_equal
import pytest

from marketdata.services import formation_panel as fp, market_signals as ms, return_crosscheck as rc
from tests.test_formation_panel import listed_case, panel, prices, succession_case
from tests.test_market_signals import CAP, factors, formation, prices_from
from tests.test_return_crosscheck import bars as rc_bars, corrections as rc_corrections, panel as rc_panel, previous_alert, returns as rc_returns, vista

FD = date(2020, 6, 30)
# the formation configuration of the v16.2 delivery (data/audits/formacao_v16_2_20261030, archived on 12/12/2026 in the tag arquivo-pre-reorganizacao)
CONFIG = Path(__file__).resolve().parent / "fixtures" / "formacao_v16_2.json"
NEW_SIGNAL_KEYS = ["market_value_reference", "signal_previous_selection_gaps", "signal_previous_selection_strict", "momentum_compound_segments"]
NEW_EVENT_KEYS = ["sibling_windows", "single_window_factor", "event_dates_strict"]
NEW_TOP_KEYS = ["liquidity_successions_cross_issuer", "return_to_last_trade", "benchmark_asof_days"]
NEW_COLUMNS = ["market_value_reference", "beta_months_gap_filled", "mom_12_1_compound", "mom_compound_mark", "return_to_last_trade_3m", "last_trade_date_3m",
               "benchmark_filled_3m"]
SCHEMA = {"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "occurrence_start": pl.String, "entry_3m": pl.Date, "exit_3m": pl.Date,
          "return_yahoo_adj_3m": pl.Float64, "return_original_3m": pl.Float64, "return_correction_type_3m": pl.String, "return_correction_evidence_3m": pl.String}


def row(symbol, fd, start="2015-01-02", entry=None, exit=None, kind=None, original=None, corrected=0.05, evidence=None, company="A"):
    return {"company_id": company, "formation_date": fd, "provider_symbol": symbol, "occurrence_start": start, "entry_3m": entry, "exit_3m": exit,
            "return_yahoo_adj_3m": corrected, "return_original_3m": original, "return_correction_type_3m": kind, "return_correction_evidence_3m": evidence}


def frame(*rows):
    return pl.DataFrame(list(rows), schema=SCHEMA)


def events(**extra):
    return {"event_corrections": {"divergence": 0.05, "material_log": 0.01, **extra}}


def keys_in(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_in(v)}
    return {k for v in value for k in keys_in(v)} if isinstance(value, list) else set()


# --- neutrality ------------------------------------------------------------------------------------------------------

def test_the_v16_2_configuration_has_none_of_the_new_keys():
    cfg = json.loads(CONFIG.read_text(encoding="utf8"))
    assert not keys_in(cfg) & set(NEW_SIGNAL_KEYS + NEW_EVENT_KEYS + NEW_TOP_KEYS)


def v16_2_block():
    return json.loads(CONFIG.read_text(encoding="utf8"))["market_signals"]


def neutral_case(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = pl.concat([prices_from(f, beta=1.1), prices_from(f, beta=0.9, symbol="AAAA4.SA")])
    data = frame(row("AAAA3.SA", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30)),
                 row("AAAA4.SA", date(2019, 12, 31), entry=date(2020, 1, 2), exit=date(2020, 3, 31), kind="documental", original=-0.3, corrected=0.1,
                     evidence="E10 (A|2019-12-31): subscrição com direito negociado"))
    return data, p, f, p.select("provider_symbol", "date").filter(pl.col("date").dt.weekday() == 3)


def test_the_v16_2_block_gives_the_old_columns_and_explicit_false_changes_nothing(tmp_path):
    data, p, f, trades = neutral_case(tmp_path)
    block = v16_2_block()
    out = ms.add_market_signals(data, p, f, CAP, block, trades=trades)
    off = {**block, **dict.fromkeys(NEW_SIGNAL_KEYS, False),
           "event_corrections": {**block["event_corrections"], **dict.fromkeys(NEW_EVENT_KEYS, False)}}
    assert_frame_equal(out, ms.add_market_signals(data, p, f, CAP, off, trades=trades))
    assert out.columns == data.columns + ms.COLUMNS + ms.EVENT_COLUMNS + ["beta_months_previous_selection"]
    assert not set(out.columns) & set(NEW_COLUMNS)


def test_the_signature_defaults_keep_every_new_behaviour_off():
    for function, name in [(ms.market_value, "reference"), (ms.previous_selections, "strict"), (ms.event_dates, "strict"), (ms.momentum_and_beta, "previous_gaps"),
                           (ms._corrected_momentum, "single_window_factor"), (fp.liquidity_successions, "cross_issuer"), (rc.build, "reapply_rule"),
                           (rc.series_bars, "single_source"), (fp.assemble, "cross_issuer_successions"), (fp.assemble, "return_to_last_trade")]:
        assert inspect.signature(function).parameters[name].default is False
    assert inspect.signature(fp.assemble).parameters["benchmark_asof_days"].default == 0
    assert inspect.signature(fp.build_returns).parameters["benchmark_asof_days"].default == 0


def test_build_returns_and_assemble_stay_the_same_without_the_keys():
    dates = [date(2022, 3, 31), date(2022, 6, 30)]
    merged = fp.assemble(panel(), prices(), dates, 365, 2)[0]
    assert not set(merged.columns) & set(NEW_COLUMNS)


# --- item 1: reference market value ----------------------------------------------------------------------------------

REFERENCE = CAP.with_columns(pl.Series("mktcap_serie_v2", [2.0e9, 8.8e9]))


def test_reference_market_value_reaches_the_formation_only_with_the_key(tmp_path):
    f = factors(tmp_path / "f.csv")
    data = formation(FD)
    p = prices_from(f, beta=1.0)
    assert "market_value_reference" not in ms.add_market_signals(data, p, f, REFERENCE).columns
    out = ms.add_market_signals(data, p, f, REFERENCE, {"market_value_reference": True}).row(0, named=True)
    assert out["market_value_reference"] == 2.0e9 and out["market_value"] == 1.5e9  # the monthly row, and me_documental is untouched


def test_reference_market_value_requires_the_column(tmp_path):
    f = factors(tmp_path / "f.csv")
    with pytest.raises(ValueError, match="mktcap_serie_v2"):
        ms.add_market_signals(formation(FD), prices_from(f, beta=1.0), f, CAP, {"market_value_reference": True})


def test_the_capitalization_read_adds_the_column_only_with_the_key():
    assert fp.capitalization_columns({}) == ["company_id", "ano_mes", "d", "finalidade", "me_documental"]
    assert fp.capitalization_columns({"market_value_reference": False}) == fp.capitalization_columns(None)
    assert fp.capitalization_columns({"market_value_reference": True})[-1] == "mktcap_serie_v2"


# --- item 2: material window reaches the sibling class -------------------------------------------------------------

def sibling_case(tmp_path, kind="documental", evidence="E10 (A|2019-12-31): subscrição com direito negociado", own_window=False):
    f = factors(tmp_path / "f.csv")
    p = pl.concat([prices_from(f, beta=1.1), prices_from(f, beta=0.9, symbol="AAAA4.SA")])
    rows = [row("AAAA3.SA", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30)),
            row("AAAA4.SA", date(2019, 12, 31), entry=date(2020, 1, 2), exit=date(2020, 3, 31), kind=kind, original=-0.3, corrected=0.1, evidence=evidence)]
    if own_window:
        rows.append(row("AAAA3.SA", date(2019, 12, 31), entry=date(2020, 1, 2), exit=date(2020, 3, 31), kind="documental", original=0.1, corrected=0.21,
                        evidence="E10 (A|2019-12-31): subscrição, janela própria"))
    return frame(*rows), p, f


def at_fd(out):
    return out.filter((pl.col("formation_date") == FD) & (pl.col("provider_symbol") == "AAAA3.SA")).row(0, named=True)


def test_a_company_event_of_the_sibling_class_restricts_the_month_and_the_momentum(tmp_path):
    data, p, f = sibling_case(tmp_path)
    plain = at_fd(ms.add_market_signals(data, p, f, CAP, events()))
    new = at_fd(ms.add_market_signals(data, p, f, CAP, events(sibling_windows=True)))
    assert plain["mom_12_1"] is not None and plain["beta_months_excluded"] == 0 and plain["mom_adjustment"] is None
    assert new["mom_12_1"] is None and new["mom_adjustment"] == "restrito_classe_irma" and new["beta_months_excluded"] > 0 and new["signal_adjusted"]


@pytest.mark.parametrize("kind,evidence", [
    ("succession_documental", "E20 E20-02, AAAA4: a janela atravessa a sucessão AAAA4 -> AAAA3 (conversao_compulsoria)"),
    ("b3_series", "E03: Omissão de provento pelo Yahoo (AAAA4.SA): JCP"),
    ("documental", "E03b E03b-28 (E03-17b), AAAA4: dividendos, o Yahoo aplica só parte"),
    ("suspend", "E08 (E08-000001): janela suspensa; OPA de uma classe"),
])
def test_a_class_event_does_not_reach_the_sibling(tmp_path, kind, evidence):
    data, p, f = sibling_case(tmp_path, kind=kind, evidence=evidence)
    assert at_fd(ms.add_market_signals(data, p, f, CAP, events(sibling_windows=True)))["mom_12_1"] == at_fd(ms.add_market_signals(data, p, f, CAP, events()))["mom_12_1"]


def test_a_sibling_copy_has_no_k_and_a_symbol_with_its_own_window_takes_no_copy(tmp_path):
    data, p, f = sibling_case(tmp_path, own_window=True)
    own = ms.correction_windows(data, 0.01)
    w = ms.sibling_windows(own, data)
    assert w.filter(pl.col("w_sibling")).height == 0 and w.height == own.height
    data, p, f = sibling_case(tmp_path)
    copy = ms.sibling_windows(ms.correction_windows(data, 0.01), data).filter(pl.col("w_sibling")).row(0, named=True)
    assert copy["provider_symbol"] == "AAAA3.SA" and copy["w_k"] is None and copy["w_return"] is None and copy["w_material"] and copy["w_type"] == "documental"


def test_the_sibling_rule_is_explicit_in_the_key(tmp_path):
    data, p, f = sibling_case(tmp_path, kind="b3_series", evidence="v9: Corrigir para a B3")
    assert ms.sibling_windows(ms.correction_windows(data, 0.01), data, {"types": ["b3_series"]}).filter(pl.col("w_sibling")).height == 1
    assert ms.sibling_windows(ms.correction_windows(data, 0.01), data, {"types": ["b3_series"], "exclude_evidence": "^v9"}).filter(pl.col("w_sibling")).height == 0


def test_a_sibling_window_still_open_is_not_used_with_known_at_formation(tmp_path):
    data, p, f = sibling_case(tmp_path)
    late = frame(row("AAAA3.SA", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30)),
                 row("AAAA4.SA", date(2020, 3, 31), entry=date(2020, 4, 1), exit=date(2020, 7, 1), kind="documental", original=-0.3, corrected=0.1,
                     evidence="E10 (A|2020-03-31): subscrição com direito negociado"))
    out = at_fd(ms.add_market_signals(late, p, f, CAP, events(sibling_windows=True, known_at_formation=True)))
    assert out["mom_12_1"] is not None and out["beta_months_excluded"] == 0


# --- item 3: internal gaps at a class switch --------------------------------------------------------------------------

def gap_case(tmp_path):
    """SAPR3/PTNT3 shape: AAAA4 was selected up to 2018-12; AAAA3 is listed since 2015 but traded only from 2018-08 on, so its occurrence start is
    old and the months missing are inside the occurrence."""
    f = factors(tmp_path / "f.csv")
    old = prices_from(f, beta=1.2, symbol="AAAA4.SA")
    new = prices_from(f, beta=1.2).with_columns(pl.when(pl.col("date") < date(2018, 8, 1)).then(0).otherwise(pl.col("volume")).alias("volume").cast(pl.Float64))
    return frame(row("AAAA4.SA", date(2018, 12, 31)), row("AAAA3.SA", FD)), pl.concat([old, new]), f


def test_months_missing_inside_the_occurrence_come_from_the_previous_selection(tmp_path):
    data, p, f = gap_case(tmp_path)
    base = {"signal_previous_selection": True, "signal_successions_single_month": True}
    plain = at_fd(ms.add_market_signals(data, p, f, CAP, base))
    new = at_fd(ms.add_market_signals(data, p, f, CAP, {**base, "signal_previous_selection_gaps": True}))
    assert plain["beta_months"] < 24 and plain["beta_capm"] is None and plain["beta_months_previous_selection"] == 0
    assert new["beta_capm"] == pytest.approx(1.2, abs=0.05) and new["beta_months_gap_filled"] == new["beta_months"] - plain["beta_months"] > 0
    assert new["beta_months_previous_selection"] == 0  # the old column keeps its meaning: months before the occurrence start
    assert new["mom_12_1"] == plain["mom_12_1"]
    assert "beta_months_gap_filled" not in ms.add_market_signals(data, p, f, CAP, base).columns


def test_a_month_of_the_selected_instrument_is_never_replaced():
    months = lambda rows: pl.DataFrame(rows, schema={"_i": pl.Int64, "date": pl.Date, "prev_date": pl.Date, "ret": pl.Float64})
    own = months([{"_i": 100, "date": date(2020, 3, 31), "prev_date": date(2020, 2, 28), "ret": 0.1}])
    other = months([{"_i": 100, "date": date(2020, 3, 31), "prev_date": date(2020, 2, 28), "ret": 0.9},
                    {"_i": 99, "date": date(2020, 2, 28), "prev_date": date(2020, 1, 31), "ret": 0.2},
                    {"_i": 90, "date": date(2019, 5, 31), "prev_date": date(2019, 4, 30), "ret": 0.3}])
    h, before, filled = ms._previous_gap_months(own, {"B": other}, [("B", date(2019, 5, 1))], date(2019, 1, 1), 101, 60)
    assert h["ret"].to_list() == [0.2, 0.1] and (before, filled) == (0, 1)  # month 100 stays its own, month 90 starts before the occurrence of B


def test_gap_key_requires_the_previous_selection(tmp_path):
    f = factors(tmp_path / "f.csv")
    with pytest.raises(ValueError, match="signal_previous_selection"):
        ms.add_market_signals(formation(FD), prices_from(f, beta=1.0), f, CAP, {"signal_previous_selection_gaps": True})


# --- item 4: momentum across segments (D13) ---------------------------------------------------------------------------

BREAK = date(2020, 1, 15)


def segmented(f, symbol="AAAA3.B3"):
    """A B3 series with an adjustment break: the bars from ``BREAK`` on are in segment 1 and halved."""
    p = prices_from(f, beta=1.0, symbol=symbol, segment_break=BREAK)
    return p.with_columns(pl.when(pl.col("date") >= BREAK).then(pl.col("adjusted_close") * 0.5).otherwise(pl.col("adjusted_close")).alias("adjusted_close"))


def expected_compound(p, start, end):
    b = p.filter(pl.col("date").is_between(start, end)).sort("date")
    before, after = b.filter(pl.col("date") < BREAK)["adjusted_close"], b.filter(pl.col("date") >= BREAK)["adjusted_close"]
    return before[-1] / before[0] * after[-1] / after[0] - 1


def test_the_compound_momentum_leaves_out_only_the_event_bar_and_the_main_column_stays_null(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = segmented(f)
    data = formation(FD, symbol="AAAA3.B3")
    plain = ms.add_market_signals(data, p, f, CAP).row(0, named=True)
    out = ms.add_market_signals(data, p, f, CAP, {"momentum_compound_segments": True}).row(0, named=True)
    assert plain["mom_12_1"] is None and out["mom_12_1"] is None and "mom_12_1_compound" not in plain
    bars = p.filter(pl.col("date") <= date(2020, 5, 31)).group_by_dynamic("date", every="1mo").agg(pl.col("date").last().alias("last")).sort("date")["last"]
    assert out["mom_12_1_compound"] == pytest.approx(expected_compound(p, bars[-12], bars[-1]))
    assert out["mom_compound_mark"] == "segmentos_compostos"


def test_the_compound_column_equals_the_main_one_where_it_exists_and_stays_unmarked(tmp_path):
    f = factors(tmp_path / "f.csv")
    out = ms.add_market_signals(formation(FD), prices_from(f, beta=1.0), f, CAP, {"momentum_compound_segments": True}).row(0, named=True)
    assert out["mom_12_1_compound"] == out["mom_12_1"] is not None and out["mom_compound_mark"] is None


def test_the_compound_momentum_reads_traded_bars_not_the_repeated_close(tmp_path):
    """fill_calendar repeats the last close with volume 0; a repeated bar is not a trade."""
    f = factors(tmp_path / "f.csv")
    p = segmented(f)
    repeated = pl.col("date").is_between(date(2020, 1, 8), date(2020, 1, 14))
    stale = p.with_columns(pl.when(repeated).then(0.0).otherwise(pl.col("volume")).alias("volume"),
                           pl.when(repeated).then(999.0).otherwise(pl.col("adjusted_close")).alias("adjusted_close"))
    out = ms.add_market_signals(formation(FD, symbol="AAAA3.B3"), stale, f, CAP, {"momentum_compound_segments": True}).row(0, named=True)
    traded = p.filter(~repeated)
    bars = traded.filter(pl.col("date") <= date(2020, 5, 31)).group_by_dynamic("date", every="1mo").agg(pl.col("date").last().alias("last")).sort("date")["last"]
    assert out["mom_12_1_compound"] == pytest.approx(expected_compound(traded, bars[-12], bars[-1]))


def test_a_material_window_over_the_span_leaves_the_compound_momentum_null(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = segmented(f)
    data = frame(row("AAAA3.B3", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30)),
                 row("AAAA3.B3", date(2019, 9, 30), entry=date(2019, 10, 1), exit=date(2019, 12, 30), kind="suspend", corrected=None, evidence="E10: subscrição"))
    options = {**events(), "momentum_compound_segments": True}
    out = ms.add_market_signals(data, p, f, CAP, options).filter(pl.col("formation_date") == FD).row(0, named=True)
    assert out["mom_12_1_compound"] is None and out["mom_compound_mark"] is None


def test_a_window_still_open_at_the_formation_does_not_stop_the_compound_momentum_with_known_at_formation(tmp_path):
    f = factors(tmp_path / "f.csv")
    data = frame(row("AAAA3.B3", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30)),
                 row("AAAA3.B3", date(2020, 3, 31), entry=date(2020, 4, 1), exit=date(2020, 7, 1), kind="suspend", corrected=None, evidence="E10: subscrição"))
    value = lambda **extra: ms.add_market_signals(data, segmented(f), f, CAP, {**events(**extra), "momentum_compound_segments": True}).filter(
        pl.col("formation_date") == FD)["mom_12_1_compound"][0]
    assert value() is None and value(known_at_formation=True) is not None


def test_the_compound_momentum_keeps_the_occurrence_start(tmp_path):
    f = factors(tmp_path / "f.csv")
    out = ms.add_market_signals(formation(FD, symbol="AAAA3.B3", start="2019-12-01"), segmented(f), f, CAP, {"momentum_compound_segments": True}).row(0, named=True)
    assert out["mom_12_1_compound"] is None and out["mom_compound_mark"] is None


# --- item 5: liquidity succession between issuers ----------------------------------------------------------------------

def cross_issuer(listed=False):
    """The same succession with the predecessor's candidates in another issuer ``E`` (a share exchange, TIMP3 > TIMS3)."""
    prices, candidates, successions = listed_case() if listed else succession_case()
    candidates = candidates.with_columns(pl.when(pl.col("ticker") == "DDD4").then(pl.lit("E")).otherwise(pl.col("company_id")).alias("company_id"))
    return prices, candidates, successions.with_columns(pl.lit("E").alias("predecessor_company_id"))


def test_a_succession_between_issuers_needs_the_key_and_measures_the_same_as_inside_one_company():
    prices, candidates, successions = cross_issuer()
    with pytest.raises(ValueError, match="liquidity_successions_cross_issuer"):
        fp.liquidity_successions(candidates, prices, successions)
    with pytest.raises(ValueError, match="Antecessor sem candidato"):
        fp.liquidity_successions(candidates, prices, successions.drop("predecessor_company_id"))
    c, p = fp.liquidity_successions(candidates, prices, successions, cross_issuer=True)
    plain_prices, plain_candidates, plain_successions = succession_case()
    same_c, same_p = fp.liquidity_successions(plain_candidates, plain_prices, plain_successions)
    assert c.filter(pl.col("ticker") == "DDD3")["liquidity_from"].to_list() == same_c.filter(pl.col("ticker") == "DDD3")["liquidity_from"].to_list() == [date(2021, 1, 4)]
    assert_frame_equal(p.sort("provider_symbol", "date"), same_p.sort("provider_symbol", "date"))


def test_a_listed_successor_also_takes_the_predecessor_of_another_issuer():
    prices, candidates, successions = cross_issuer(listed=True)
    c, p = fp.liquidity_successions(candidates, prices, successions, cross_issuer=True)
    row_d = c.filter(pl.col("ticker") == "DDD3").row(0, named=True)
    assert row_d["liquidity_alias"] == "DDD3.SA|2021-10-01" and row_d["liquidity_alias_start"] == date(2021, 1, 4)


def test_an_empty_predecessor_company_means_the_same_company():
    prices, candidates, successions = succession_case()
    blank = successions.with_columns(pl.lit("").alias("predecessor_company_id"))
    c, _ = fp.liquidity_successions(candidates, prices, blank)  # empty: no key needed, nothing to declare
    c2, _ = fp.liquidity_successions(candidates, prices, blank, cross_issuer=True)
    assert_frame_equal(c.sort("company_id", "ticker"), c2.sort("company_id", "ticker"))


def test_the_cross_issuer_join_goes_by_company_and_a_shared_successor_symbol_raises():
    prices, candidates, successions = cross_issuer()
    # without the key the join is by symbol: the same symbol in an unrelated company takes the history; with it, a clear refusal
    other = candidates.filter(pl.col("ticker") == "DDD3").with_columns(pl.lit("X").alias("company_id"), pl.lit("iX").alias("instrument_id"))
    with pytest.raises(ValueError, match="Sucessor em mais de uma companhia"):
        fp.liquidity_successions(pl.concat([candidates, other]), prices, successions, cross_issuer=True)


# --- item 6: predecessor pair without rows ------------------------------------------------------------------------------

def test_a_pair_without_rows_is_silent_without_the_key_and_raises_with_it(tmp_path):
    f = factors(tmp_path / "f.csv")
    pair = [{"company_id": "A", "predecessor": "NO_ROWS"}]
    p = prices_from(f, beta=1.0)
    base = {"signal_previous_selection": True, "signal_previous_selection_predecessors": pair}
    assert ms.add_market_signals(formation(FD), p, f, CAP, base).height == 1
    with pytest.raises(ValueError, match="NO_ROWS"):
        ms.add_market_signals(formation(FD), p, f, CAP, {**base, "signal_previous_selection_strict": True})


def test_a_predecessor_only_with_unselected_rows_counts_as_without_rows(tmp_path):
    data = pl.concat([formation(FD), formation(FD, symbol=None).with_columns(pl.lit("B").alias("company_id"))])
    with pytest.raises(ValueError, match="B"):
        ms.previous_selections(data, [{"company_id": "A", "predecessor": "B"}], strict=True)
    assert ms.previous_selections(data, [{"company_id": "A", "predecessor": "B"}]) == {}


# --- item 7: inherited labels and the first-file rule ------------------------------------------------------------------

NO_FLAG = {"flag": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date})}


def alerts_with(label, correction=None, b=None, **kw):
    r = rc_returns([("A", "AAAA3.SA", 0.10)])
    b = b if b is not None else rc_bars("AAAA3.B3", 100.0, 110.0, inside={"break_reason": "recorded_event_without_ratio"})
    c = rc_corrections([("A", correction)] if correction else [])
    return rc.build(previous_alert("A", label), r, r, rc_panel([("A", "AAAA3", None)]), c, c, b, vista(), flags=NO_FLAG, **kw)


def test_an_inherited_concordante_takes_the_break_label_only_with_the_key():
    assert alerts_with("concordante")[0]["return_cross_check"].to_list() == ["concordante"]
    alerts, details = alerts_with("concordante", reapply_rule=True)
    assert alerts["return_cross_check"].to_list() == ["sem_comparacao_b3_quebra"]
    assert details["reapplied"].select("rotulo_anterior", "rotulo_novo").rows() == [("concordante", "sem_comparacao_b3_quebra")]
    assert "reapplied" not in alerts_with("concordante")[1]


@pytest.mark.parametrize("label", ["yahoo_confirmado", "divergente_inconclusivo", "somente_yahoo"])
def test_a_label_other_than_concordante_is_not_reapplied(label):
    assert alerts_with(label, reapply_rule=True)[0]["return_cross_check"].to_list() == [label]


def test_a_corrected_window_and_a_window_without_break_or_bars_stay():
    assert alerts_with("concordante", correction="b3_series", reapply_rule=True)[0]["return_cross_check"].to_list() == ["concordante"]
    assert alerts_with("concordante", b=rc_bars("AAAA3.B3", 100.0, 110.0), reapply_rule=True)[0]["return_cross_check"].to_list() == ["concordante"]
    assert alerts_with("concordante", b=rc_bars("ZZZZ3.B3", 100.0, 110.0), reapply_rule=True)[0]["return_cross_check"].to_list() == ["concordante"]


def test_series_bars_refuses_a_symbol_in_two_files_only_with_the_key(tmp_path):
    a, b = tmp_path / "a.parquet", tmp_path / "b.parquet"
    rc_bars("AAAA3.B3", 100.0, 110.0).write_parquet(a)
    rc_bars("AAAA3.B3", 50.0, 55.0).write_parquet(b)
    assert rc.series_bars([a, b], {"AAAA3.B3"}).height == 3  # the old rule: first file wins per bar
    with pytest.raises(ValueError, match="dois arquivos"):
        rc.series_bars([a, b], {"AAAA3.B3"}, single_source=True)
    assert rc.series_bars([a], {"AAAA3.B3"}, single_source=True).height == 3


def test_series_bars_refuses_a_repeated_bar_with_the_key(tmp_path):
    a = tmp_path / "a.parquet"
    pl.concat([rc_bars("AAAA3.B3", 100.0, 110.0), rc_bars("AAAA3.B3", 100.0, 110.0)]).write_parquet(a)
    with pytest.raises(ValueError, match="barra repetida"):
        rc.series_bars([a], {"AAAA3.B3"}, single_source=True)


# --- item 8: queue of the B3 break bars (D8) ---------------------------------------------------------------------------

G_PREV, G_BAR = date(2019, 3, 26), date(2019, 3, 27)


def gshp3_bars(**patch):
    base = {"provider_symbol": "GSHP3.B3", "date": G_BAR, "close_raw": 1.40, "adjustment_segment": 1, "break_reason": "recorded_event_without_ratio",
            "events": "BONIFICACAO+DIVIDENDO", "cash_per_share": 3.0696, "share_ratio": 1.0}
    rows = [{**base, "date": G_PREV, "close_raw": 7.16, "adjustment_segment": 0, "break_reason": None, "events": None, "cash_per_share": 0.0},
            {**base, **patch}, {**base, "date": date(2019, 3, 28), "close_raw": 1.25, "break_reason": None, "events": None, "cash_per_share": 0.0}]
    return pl.DataFrame(rows, schema={"provider_symbol": pl.String, "date": pl.Date, "close_raw": pl.Float64, "adjustment_segment": pl.Int64, "break_reason": pl.String,
                                      "events": pl.String, "cash_per_share": pl.Float64, "share_ratio": pl.Float64})


GSHP3_YAHOO = pl.DataFrame({"provider_symbol": ["GSHP3.SA"] * 2, "date": [G_PREV, G_BAR], "adjusted_close": [147.251282, 50.399597]})
GSHP3_WINDOW = pl.DataFrame({"company_id": ["BR_CVM_021008"], "formation_date": [date(2018, 12, 31)], "provider_symbol": ["GSHP3.SA"], "entry": [date(2019, 1, 2)],
                             "exit": [date(2019, 4, 1)], "return_yahoo_adj": [-0.541], "correction_type": [None]},
                            schema_overrides={"correction_type": pl.String})


def test_gshp3_is_queued_with_its_logs_and_marked_as_divergent():
    q = rc.break_bar_queue(GSHP3_WINDOW, GSHP3_YAHOO, gshp3_bars())
    assert q.height == 1
    r = q.row(0, named=True)
    assert r["date"] == G_BAR and r["prev_date"] == G_PREV and r["b3_symbol"] == "GSHP3.B3" and r["events"] == "BONIFICACAO+DIVIDENDO"
    assert r["ln_yahoo"] == pytest.approx(math.log(50.399597 / 147.251282)) and r["ln_bruto"] == pytest.approx(math.log(1.40 / 7.16))
    assert r["fator_provento"] == pytest.approx(0.5713, abs=1e-4)  # the provider applied only the dividend
    assert r["fator_residual"] == pytest.approx(2.92, abs=0.005) and r["razao_documentada"] is None
    assert r["situacao"] == "sem_razao_documentada" and r["diverge"]


def test_a_matching_expected_move_without_a_ratio_proves_nothing():
    r = rc.break_bar_queue(GSHP3_WINDOW, GSHP3_YAHOO, gshp3_bars()).row(0, named=True)
    assert r["ln_esperado"] is None  # with no ratio there is no expected move: ln(bruto) - ln(provento) would equal ln(Yahoo) and look fine


def test_a_documented_ratio_gives_the_expected_move_and_the_divergence():
    documented = pl.DataFrame({"provider_symbol": ["GSHP3.B3"], "date": [G_BAR], "razao_documentada": [2.92]})
    r = rc.break_bar_queue(GSHP3_WINDOW, GSHP3_YAHOO, gshp3_bars(), documented).row(0, named=True)
    assert r["ln_esperado"] == pytest.approx(math.log(1.40 / 7.16) + math.log(2.92) - math.log((7.16 - 3.0696) / 7.16))
    assert r["fator_residual"] == pytest.approx(1.0, abs=0.005) and r["situacao"] == "diverge" and r["diverge"]


def test_a_provider_that_applied_the_documented_ratio_agrees():
    yahoo = GSHP3_YAHOO.with_columns(pl.Series("adjusted_close", [147.251282, 147.251282 * 1.40 * 2.92 / (7.16 - 3.0696)]))
    documented = pl.DataFrame({"provider_symbol": ["GSHP3.B3"], "date": [G_BAR], "razao_documentada": [2.92]})
    r = rc.break_bar_queue(GSHP3_WINDOW, yahoo, gshp3_bars(), documented).row(0, named=True)
    assert r["situacao"] == "confere" and not r["diverge"]


def test_a_quiet_break_bar_is_listed_without_the_mark_and_a_missing_provider_bar_is_named():
    quiet = GSHP3_YAHOO.with_columns(pl.Series("adjusted_close", [100.0, 99.0]))
    r = rc.break_bar_queue(GSHP3_WINDOW, quiet, gshp3_bars()).row(0, named=True)
    assert r["situacao"] == "sem_razao_documentada" and not r["diverge"]
    r = rc.break_bar_queue(GSHP3_WINDOW, GSHP3_YAHOO.head(1), gshp3_bars()).row(0, named=True)
    assert r["situacao"] == "sem_barra_yahoo" and not r["diverge"]


def test_the_queue_leaves_out_corrected_windows_b3_windows_and_bars_outside_the_window():
    corrected = GSHP3_WINDOW.with_columns(pl.lit("documental").alias("correction_type"))
    b3 = GSHP3_WINDOW.with_columns(pl.lit("GSHP3.B3").alias("provider_symbol"))
    before = GSHP3_WINDOW.with_columns(pl.lit(date(2019, 3, 27)).alias("entry"))  # the window is (entry, exit]
    for w in (corrected, b3, before):
        assert rc.break_bar_queue(w, GSHP3_YAHOO, gshp3_bars()).height == 0


def test_a_segment_change_without_a_reason_is_a_break_bar_and_the_series_close_serves_as_raw():
    bars = gshp3_bars(break_reason=None).rename({"close_raw": "close"})
    assert rc.break_bar_queue(GSHP3_WINDOW, GSHP3_YAHOO, bars)["date"].to_list() == [G_BAR]


def test_the_queue_is_pure():
    w, y, b = GSHP3_WINDOW.clone(), GSHP3_YAHOO.clone(), gshp3_bars()
    assert_frame_equal(rc.break_bar_queue(w, y, b), rc.break_bar_queue(w, y, b))
    assert_frame_equal(w, GSHP3_WINDOW)
    assert_frame_equal(y, GSHP3_YAHOO)
    assert_frame_equal(b, gshp3_bars())


# --- item 9: return to the last trade -----------------------------------------------------------------------------------

def delisted(segment_from=None):
    """AAA3.SA stops trading on 2022-05-16 and the series repeats its last close with volume 0 for a few days, then ends."""
    p = prices().with_columns(pl.lit(0).alias("adjustment_segment"))
    a = pl.col("provider_symbol") == "AAA3.SA"
    p = p.filter(~(a & (pl.col("date") > date(2022, 5, 27))))
    p = p.with_columns(pl.when(a & (pl.col("date") > date(2022, 5, 16))).then(0).otherwise(pl.col("volume")).alias("volume"))
    if segment_from is not None:
        p = p.with_columns(pl.when(a & (pl.col("date") >= segment_from)).then(1).otherwise(pl.col("adjustment_segment")).alias("adjustment_segment"))
    return p


def last_trade_row(p, **kw):
    merged = fp.assemble(panel(), p, [date(2022, 3, 31)], 365, 2, return_to_last_trade=True, **kw)[0]
    return merged.filter(pl.col("provider_symbol") == "AAA3.SA").row(0, named=True)


def test_the_return_to_the_last_trade_uses_the_traded_bar_and_keeps_the_return_null():
    p = delisted()
    plain = fp.assemble(panel(), p, [date(2022, 3, 31)], 365, 2)[0]
    assert "return_to_last_trade_3m" not in plain.columns
    r = last_trade_row(p)
    assert r["return_status_3m"] == "adjusted_close_missing_at_endpoint" and r["return_yahoo_adj_3m"] is None
    last = p.filter((pl.col("provider_symbol") == "AAA3.SA") & (pl.col("date") == date(2022, 5, 16)))["adjusted_close"][0]
    assert r["last_trade_date_3m"] == date(2022, 5, 16) and r["return_to_last_trade_3m"] == pytest.approx(last / r["entry_adjusted_3m"] - 1)


def test_a_b3_trade_proves_the_last_bar():
    p = delisted()
    trades = pl.DataFrame({"provider_symbol": ["AAA3.SA"], "date": [date(2022, 5, 20)]})
    returns, _ = fp.build_returns(fp.select_statements(panel(), [date(2022, 3, 31)], 365), p, fp.market_calendar(p, 2), trades=trades)
    r = fp.last_trade_returns(returns, p, trades).filter(pl.col("provider_symbol") == "AAA3.SA").row(0, named=True)
    assert r["last_trade_date"] == date(2022, 5, 20)


def test_a_last_trade_in_another_segment_gives_no_return():
    r = last_trade_row(delisted(segment_from=date(2022, 5, 2)))
    assert r["return_status_3m"] == "adjusted_close_missing_at_endpoint" and r["return_to_last_trade_3m"] is None and r["last_trade_date_3m"] is None


def test_an_observed_window_has_no_last_trade_return():
    merged = fp.assemble(panel(), prices(), [date(2022, 3, 31)], 365, 2, return_to_last_trade=True)[0]
    assert merged.filter(pl.col("return_status_3m") == "observed")["return_to_last_trade_3m"].null_count() == merged.filter(pl.col("return_status_3m") == "observed").height


def test_a_suspended_window_loses_the_last_trade_return():
    p = delisted()
    window = fp.build_returns(fp.select_statements(panel(), [date(2022, 3, 31)], 365), p, fp.market_calendar(p, 2))[0].filter(pl.col("provider_symbol") == "AAA3.SA")
    corrections = window.select("company_id", "formation_date", "entry", "exit", "provider_symbol").with_columns(
        pl.lit("janela suspensa").alias("evidence"), pl.lit("suspend").alias("correction_type"))
    r = last_trade_row(p, corrections=corrections)
    assert r["return_status_3m"] == "suspended_by_review" and r["return_to_last_trade_3m"] is None


# --- item 10: small ones ------------------------------------------------------------------------------------------------

def benchmark_case():
    p = prices()
    entry = date(2022, 4, 4)  # first session after 2022-03-31 here (2022-04-01 is a holiday without trades)
    index = p.filter(pl.col("provider_symbol") == "AAA3.SA").with_columns(pl.lit("^BVSP").alias("provider_symbol"), (pl.col("adjusted_close") * 3).alias("adjusted_close"))
    empty = index.with_columns(pl.when(pl.col("date") == entry).then(None).otherwise(pl.col("adjusted_close")).alias("adjusted_close"))
    return p, empty, fp.select_statements(panel(), [date(2022, 3, 31)], 365), entry


def test_a_benchmark_without_a_close_at_the_end_takes_the_last_close_with_the_key():
    p, index, formation_rows, entry = benchmark_case()
    cal = fp.market_calendar(p, 2)
    plain, names = fp.build_returns(formation_rows, p, cal, benchmark=index)
    assert not plain["benchmark_available"].any() and "benchmark_filled" not in plain.columns and "benchmark_filled" not in names
    new, names = fp.build_returns(formation_rows, p, cal, benchmark=index, benchmark_asof_days=5)
    a = new.filter(pl.col("provider_symbol") == "AAA3.SA").row(0, named=True)
    before = index.filter((pl.col("date") < entry) & pl.col("adjusted_close").is_not_null()).sort("date")["adjusted_close"][-1]
    assert a["benchmark_available"] and a["benchmark_filled"] and a["benchmark_entry_adjusted"] == before and names["benchmark_filled"] == "benchmark_filled_3m"
    assert a["benchmark_return"] == pytest.approx(a["benchmark_exit_adjusted"] / before - 1)


def test_the_benchmark_tolerance_limits_the_look_back():
    p, index, formation_rows, entry = benchmark_case()
    new, _ = fp.build_returns(formation_rows, p, fp.market_calendar(p, 2), benchmark=index.filter(pl.col("date") >= entry), benchmark_asof_days=5)
    assert not new["benchmark_available"].any()


def test_a_session_with_a_close_is_not_filled():
    p, index, formation_rows, _ = benchmark_case()
    full = index.with_columns(pl.col("adjusted_close").fill_null(30.0))
    cal = fp.market_calendar(p, 2)
    old = fp.build_returns(formation_rows, p, cal, benchmark=full)[0]
    new = fp.build_returns(formation_rows, p, cal, benchmark=full, benchmark_asof_days=5)[0]
    assert not new["benchmark_filled"].any()
    assert_frame_equal(old.sort("company_id"), new.drop("benchmark_filled").sort("company_id"))


@pytest.mark.parametrize("text", ["grupamento 10/1 aprovado", "razão de 10/1", "na proporção 3/4", "bid/ask 1,10/1,05", "fator 10/1", "preço 1.10/1.05"])
def test_a_ratio_written_as_dd_mm_is_a_date_only_without_the_key(text):
    entry, exit = date(2019, 12, 1), date(2020, 6, 30)
    assert ms.event_dates(text, entry, exit)  # the old reading: a date
    assert ms.event_dates(text, entry, exit, strict=True) == []


@pytest.mark.parametrize("text,expected", [("ex em 28/03 e aviso", date(2020, 3, 28)), ("O fator do Yahoo em 28/03 (1,05)", date(2020, 3, 28)),
                                           ("(06/03, 13-14/03, 14/04)", date(2020, 3, 6)), ("data 2020-03-28", date(2020, 3, 28)), ("28/03/2020, 1,5", date(2020, 3, 28))])
def test_real_dates_stay_with_the_strict_reading(text, expected):
    entry, exit = date(2019, 12, 1), date(2020, 6, 30)
    assert expected in ms.event_dates(text, entry, exit, strict=True)


def test_reconstructed_months_of_a_window_are_not_counted_twice_with_the_key():
    """A b3_series window with one reconstructed month (B3 = 2 x provider) and one excluded month: k = 1,5 already covers the reconstructed one."""
    months = pl.DataFrame({"prev_date": [date(2019, 12, 31), date(2020, 1, 31), date(2020, 2, 28)], "date": [date(2020, 1, 31), date(2020, 2, 28), date(2020, 3, 31)],
                           "ret": [1.0, None, 0.5], "ret_provider": [0.0, 0.0, 0.0], "replaced": [True, False, True], "excluded": [False, True, False]},
                          schema_overrides={"ret": pl.Float64})
    window = pl.DataFrame({"w_entry": [date(2020, 1, 2)], "w_exit": [date(2020, 2, 28)], "w_k": [1.5], "w_type": ["b3_series"]})
    span = {"mom_12_1": 0.0, "mom_start_date": date(2019, 12, 31), "mom_end_date": date(2020, 3, 31)}
    assert ms._corrected_momentum(span, months, window)["mom_12_1"] == pytest.approx(2.0 * 1.5 * 1.5 - 1)
    # the month inside the window leaves the product, the one outside it stays
    assert ms._corrected_momentum(span, months, window, single_window_factor=True)["mom_12_1"] == pytest.approx(1.5 * 1.5 - 1)


def test_the_block_keys_reach_the_momentum(tmp_path, monkeypatch):
    f = factors(tmp_path / "f.csv")
    data, p = frame(row("AAAA3.SA", FD, entry=date(2020, 7, 1), exit=date(2020, 9, 30))), prices_from(f, beta=1.0)
    seen = []
    original = ms._corrected_momentum
    monkeypatch.setattr(ms, "_corrected_momentum", lambda *args: seen.append(args[3:]) or original(*args))
    ms.add_market_signals(data, p, f, CAP, events())
    ms.add_market_signals(data, p, f, CAP, events(single_window_factor=True, event_dates_strict=True))
    assert seen == [(False, False, False), (False, True, True)]


# --- item 11: dead code ---------------------------------------------------------------------------------------------------

def test_vista_sessions_is_gone_and_classify_keeps_its_vista_frame():
    assert not hasattr(rc, "vista_sessions")
    assert "vista" in inspect.signature(rc.classify).parameters and "vista" in inspect.signature(rc.build).parameters
