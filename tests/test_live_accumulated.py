"""Year to date of the ITR contradicted by its own document (marketdata/live/accumulated.py, 09/12/2026): the list the preparation writes."""
import json

import polars as pl
import pytest

from marketdata.live import accumulated as acc

RULE = {"version": "r", "decisao": "teste", "statements": ["DRE"], "mirror_tolerance": 0.05, "factor": 1000, "factor_tolerance": 0.05, "floor": 1_000_000.0,
        "confirm_tolerance": 0.05, "restated_row_decides": True, "first_quarter": True}


def _key(ref, version, number, doc_type="ITR"):
    return f"C|{doc_type}|{ref}|{version}|{number}"


def _doc(key):
    _, doc_type, ref, version, number = key.split("|")
    return {"document_key": key, "document_id": number, "company_id": "C", "document_type": doc_type, "reference_date": ref, "filing_version": int(version),
            "filing_date": ref}


def _row(key, start, value, code="3.11", statement="DRE", order="ÚLTIMO", consolidated=True, end=None):
    _, doc_type, ref, _, number = key.split("|")
    end = end or ref
    return {"canonical_id": f"{key}#{statement}#{code}#{consolidated}#{start}#{end}#{order}", "company_id": "C", "document_id": number, "document_key": key,
            "document_type": doc_type, "reference_date": ref, "statement_type": statement, "consolidated": consolidated, "currency": "REAL", "scale": "MIL",
            "account_code": code, "start_date": start, "end_date": end, "exercise_order": order, "equity_column": None, "quality_status": "available",
            "analytic_value": value}


Q1, Q2, Q3 = _key("2025-03-31", 1, 1), _key("2025-06-30", 1, 2), _key("2025-09-30", 1, 3)
# 004448 in the ITR of the second quarter of 2025, consolidated net income (R$): first quarter, quarter alone and the six months with the sign flipped
FIRST = [_row(Q1, "2025-01-01", -1_106_905_000.0)]
SECOND = [_row(Q2, "2025-04-01", -861_663_000.0), _row(Q2, "2025-01-01", 1_937_029_000.0)]


def _found(rows, rule=RULE, extra=(), filed=None):
    docs = pl.DataFrame([_doc(k) | ({"filing_date": filed[k]} if k in (filed or {}) else {}) for k in sorted({r["document_key"] for r in rows} | set(extra))])
    return acc.contradicted(pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}), docs, rule)


def test_a_year_to_date_with_the_sign_flipped_is_listed_with_its_row_and_document():
    found = _found(FIRST + SECOND)
    assert found.height == 1
    r = found.row(0, named=True)
    assert r["canonical_id"] == SECOND[1]["canonical_id"] and r["document_key"] == Q2 and r["caso"] == acc.MIRROR
    assert r["esperado"] == -1_968_568_000.0 and r["acumulado_anterior"] == -1_106_905_000.0 and round(r["razao"], 3) == -0.984
    guard = acc.guard(found, RULE)
    assert guard["contradicted"] == {SECOND[1]["canonical_id"]: {"case": acc.MIRROR, "document_key": Q2, "quarter_alone": SECOND[0]["canonical_id"], "verdicts": [],
                                                                     "same_year_to_date": [], "same_quarter_alone": []}}
    assert guard["version"].startswith("r-") and guard["rule_version"] == "r" and acc.guard(_found(FIRST), RULE)["version"] != guard["version"]


def test_a_year_to_date_a_thousand_times_apart_is_listed_and_an_ordinary_difference_is_not():
    third = lambda ytd: [_row(Q2, "2025-01-01", -145_470_000.0, code="3.05"), _row(Q3, "2025-07-01", -35_467_000.0, code="3.05"),
                         _row(Q3, "2025-01-01", ytd, code="3.05")]
    assert _found(third(-180_937.0))["caso"].to_list() == [acc.FACTOR]  # the nine months in thousands of the unit of the rest
    assert _found(third(-180_937_000_000.0))["caso"].to_list() == [acc.FACTOR]
    assert _found(third(-180_937_000.0)).height == 0  # coherent
    assert _found(third(-150_000_000.0)).height == 0  # 17% apart: the rule that prefers the year to date still decides
    assert _found(third(-1_809_370_000.0)).height == 0  # ten times is not the rule
    assert _found(third(170_000_000.0)).height == 0  # opposite sign but 6% away from the mirror


def test_small_accounts_zeros_and_other_rows_are_not_listed():
    small = [_row(Q1, "2025-01-01", -300_000.0), _row(Q2, "2025-04-01", -100_000.0), _row(Q2, "2025-01-01", 400_000.0)]
    assert _found(small).height == 0  # the difference does not pass the floor
    assert _found(FIRST + [_row(Q2, "2025-04-01", -861_663_000.0), _row(Q2, "2025-01-01", 0.0)]).height == 0
    assert _found(SECOND, extra=[Q1]).height == 0  # without the prior year to date there is nothing to compare
    penultimate = [_row(Q2, "2025-04-01", -861_663_000.0, order="PENÚLTIMO"), _row(Q2, "2025-01-01", 1_937_029_000.0, order="PENÚLTIMO")]
    assert _found(FIRST + penultimate).height == 0  # only the current exercise
    other = [_row(Q1, "2025-01-01", -1_106_905_000.0, statement="DFC_MI", code="6.01"), _row(Q2, "2025-04-01", -861_663_000.0, statement="DFC_MI", code="6.01"),
             _row(Q2, "2025-01-01", 1_937_029_000.0, statement="DFC_MI", code="6.01")]
    assert _found(other).height == 0  # only the statements of the rule
    individual = [_row(Q1, "2025-01-01", -1_106_905_000.0, consolidated=False)]
    assert _found(individual + SECOND).height == 0  # the scopes are not mixed
    annual = _key("2025-06-30", 1, 9, "DFP")
    assert _found(FIRST + [_row(annual, "2025-04-01", -861_663_000.0), _row(annual, "2025-01-01", 1_937_029_000.0)]).height == 0  # only the ITR


def test_every_version_is_tested_and_a_prior_version_that_reconciles_frees_the_row():
    second_v2 = _key("2025-06-30", 2, 20)
    fixed = [_row(second_v2, "2025-04-01", -861_663_000.0), _row(second_v2, "2025-01-01", -1_968_568_000.0)]
    found = _found(FIRST + SECOND + fixed)
    assert found["document_key"].to_list() == [Q2]  # the corrected version is not listed, the first one still is
    first_v2 = _key("2025-03-31", 2, 10)
    # a second version of the first quarter that makes the six months coherent: nothing proves the year to date wrong
    assert _found(FIRST + SECOND + [_row(first_v2, "2025-01-01", 2_798_692_000.0)]).height == 0
    assert _found(FIRST + SECOND + [_row(first_v2, "2025-01-01", -1_100_000_000.0)]).height == 1  # both versions give the same case


def test_a_fiscal_year_that_does_not_start_in_january_is_compared_by_its_own_start():
    a, b = _key("2022-09-30", 1, 1), _key("2022-12-31", 1, 2)
    rows = [_row(a, "2022-07-01", -6_441_099.0, code="3.05"), _row(b, "2022-10-01", -3_000_000.0, code="3.05"), _row(b, "2022-07-01", -9_441_099_000.0, code="3.05")]
    assert _found(rows)["caso"].to_list() == [acc.FACTOR]


def test_the_rule_file_is_registered_and_a_malformed_one_is_refused(tmp_path):
    from pathlib import Path

    from marketdata.live import update

    rule = acc.settings(Path(__file__).resolve().parents[1])
    assert rule["statements"] == ["DRE"] and rule["factor"] == 1000 and rule["mirror_tolerance"] == 0.05 and rule["floor"] == 1_000_000.0
    assert update.ACCUMULATED == acc.RULE and update.ACCUMULATED in update.CONTRACT_RULES and acc.settings(tmp_path) is None
    for bad in ({"version": ""}, {"statements": []}, {"factor": 1}, {"mirror_tolerance": 0.6}, {"floor": "1"}, {"factor_tolerance": True}, {"extra": 1},
                {"confirm_tolerance": 0.5}, {"restated_row_decides": "sim"}, {"first_quarter": 1}):
        with pytest.raises(ValueError):
            acc.validate(RULE | bad)
    with pytest.raises(ValueError):  # the rule file before the tie-break
        acc.validate({k: v for k, v in RULE.items() if k != "confirm_tolerance"})
    with pytest.raises(ValueError):  # the rule file before the first quarter
        acc.validate({k: v for k, v in RULE.items() if k != "first_quarter"})
    assert rule["first_quarter"] is True


def test_the_next_itr_says_which_of_the_two_rows_is_wrong_by_filing_date():
    # researcher's second decision of 09/12/2026: the year to date of the next ITR minus its quarter alone is the year to date of this date
    third = lambda key, alone, nine: [_row(key, "2025-07-01", alone), _row(key, "2025-01-01", nine)]
    verdicts = lambda rows, **k: json.loads(_found(FIRST + SECOND + rows, **k).row(0, named=True)["desempates"])
    # 004448: the ITR of the third quarter implies -1,952,629 thousand for the six months, 0.8% from first quarter plus quarter alone
    assert verdicts(third(Q3, -500_000_000.0, -2_452_629_000.0)) == [["2025-09-30", acc.ACCUMULATED_WRONG, Q3]]
    # 008893's pattern: the next ITR repeats the year to date, so the quarter alone is the wrong row
    assert verdicts(third(Q3, -500_000_000.0, 1_437_029_000.0)) == [["2025-09-30", acc.ALONE_WRONG, Q3]]
    assert verdicts(third(Q3, -500_000_000.0, -900_000_000.0)) == [["2025-09-30", acc.INCONCLUSIVE, Q3]]
    assert verdicts([]) == [] and verdicts([_row(Q3, "2025-01-01", -2_452_629_000.0)]) == []  # no next ITR, or one without its quarter alone
    # every version of the next ITR, by filing date; one without a date is not a proof
    v2 = _key("2025-09-30", 2, 4)
    both = third(Q3, -500_000_000.0, -900_000_000.0) + third(v2, -500_000_000.0, -2_452_629_000.0)
    assert verdicts(both, filed={Q3: "2025-11-14", v2: "2026-01-20"}) == [["2025-11-14", acc.INCONCLUSIVE, Q3], ["2026-01-20", acc.ACCUMULATED_WRONG, v2]]
    assert verdicts(both, filed={Q3: "2025-11-14", v2: None}) == [["2025-11-14", acc.INCONCLUSIVE, Q3]]
    found = _found(FIRST + SECOND + both, filed={Q3: "2025-11-14", v2: "2026-01-20"})
    assert found.height == 1 and acc.guard(found, RULE)["contradicted"][SECOND[1]["canonical_id"]]["verdicts"][-1] == ["2026-01-20", acc.ACCUMULATED_WRONG, v2]
    # the ITR of the third quarter has no next ITR in the year: its contradiction is never decided
    late = [_row(Q2, "2025-01-01", -145_470_000.0, code="3.05"), _row(Q3, "2025-07-01", -35_467_000.0, code="3.05"), _row(Q3, "2025-01-01", -180_937.0, code="3.05"),
            _row(_key("2025-12-31", 1, 5, "DFP"), "2025-01-01", -200_000_000.0, code="3.05")]
    assert json.loads(_found(late).row(0, named=True)["desempates"]) == []


def test_the_preparation_writes_the_guard_in_both_views(tmp_path):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    rows = FIRST + SECOND
    # the income of the owners is only in the basic table
    owners = [_row(Q1, "2025-01-01", -1_000_000_000.0, code="3.11.01"), _row(Q2, "2025-04-01", -800_000_000.0, code="3.11.01"), _row(Q2, "2025-01-01", 1_800_000_000.0, code="3.11.01")]
    pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(run.base / "current_candidate_accounts_v17.parquet")
    pl.DataFrame([_doc(Q1), _doc(Q2)]).write_parquet(tmp_path / update.DOCUMENTS)
    pl.DataFrame([_doc(Q1), _doc(Q2)]).write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"] is None and not (inputs / "acumulados_contraditados.csv").exists()  # without the rule file nothing is written
    (tmp_path / update.ACCUMULATED).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE), encoding="utf8")
    with pytest.raises(ValueError, match="faltam tabelas"):  # every account table the engine reads, or nothing
        update._revenue_breaks(run, {}, [], inputs)
    for suffix in update.VARIANTS.values():
        for stage in update.STAGES:
            pl.DataFrame(rows + owners if stage == "basic" else rows, schema_overrides={"equity_column": pl.String}).write_parquet(
                run.base / f"{stage}_candidate_accounts_v17{suffix}.parquet")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"] == {"linhas": 2, "documentos": 1, "companhias": 1, "por_caso": {acc.MIRROR: 2}, "linhas_repetidas": 0,
                                                   "por_desempate": {"sem_itr_seguinte": 2},
                                                   "primeiro_trimestre": {"pares": 0, "documentos": 0, "companhias": 0, "por_caso": {}, "linhas_repetidas": 0,
                                                                          "por_desempate": {}}}
    assert pl.read_csv(inputs / "primeiros_trimestres_contraditados.csv").height == 0
    assert pl.read_csv(inputs / "acumulados_contraditados.csv").height == 2
    for name in update.CONTRACTS:
        for target in (inputs / name, inputs / update._restated_name(name)):
            guard = json.loads(target.read_text("utf8"))["accepted_quarters"]["accumulated_contradiction_guard"]
            assert set(guard["contradicted"]) == {SECOND[1]["canonical_id"], owners[2]["canonical_id"]} and guard["version"] == receipt["contratos"][name]["acumulado_contraditado"]


def test_the_same_wrong_number_in_another_row_is_listed_and_a_restated_row_decides():
    # conference of 09/12/2026, part I. 004448: the ITR of the second quarter of 2026 repeats the six months of 2025 with the sign flipped
    # (+1,937,473 thousand) in its comparative column, another canonical_id, and the accumulated route of 2026-06 read it
    n2 = _key("2026-06-30", 1, 9)
    docs = pl.DataFrame([_doc(k) for k in (Q1, Q2, Q3, n2)])
    twin = _row(n2, "2025-01-01", 1_937_473_000.0, order="PENÚLTIMO", end="2025-06-30")
    alone_twin = _row(n2, "2025-04-01", -861_663_000.0, order="PENÚLTIMO", end="2025-06-30")
    other = [_row(n2, "2026-01-01", 5.0), _row(n2, "2025-01-01", 1_937_473_000.0, code="3.05", order="PENÚLTIMO", end="2025-06-30")]
    found = _found(FIRST + SECOND)
    extended = acc.extend(found, pl.DataFrame(FIRST + SECOND + [twin, alone_twin] + other, schema_overrides={"equity_column": pl.String}), docs, RULE)
    r = extended.row(0, named=True)
    assert json.loads(r["mesmo_acumulado"]) == [twin["canonical_id"]] and json.loads(r["mesmo_isolado"]) == [alone_twin["canonical_id"]]
    assert json.loads(r["desempates"]) == []  # a row that repeats the number proves nothing: the error is copied forward
    entry = acc.guard(extended, RULE)["contradicted"][SECOND[1]["canonical_id"]]
    assert entry["same_year_to_date"] == [twin["canonical_id"]] and entry["same_quarter_alone"] == [alone_twin["canonical_id"]]
    # the comparative of the next year brings the six months restated to what the quarters give: the year to date was the wrong row
    fixed = _row(n2, "2025-01-01", -1_968_000_000.0, order="PENÚLTIMO", end="2025-06-30")
    rows = pl.DataFrame(FIRST + SECOND + [fixed, alone_twin], schema_overrides={"equity_column": pl.String})
    r = acc.extend(found, rows, docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2026-06-30", acc.ACCUMULATED_WRONG, n2]] and json.loads(r["mesmo_acumulado"]) == []
    assert json.loads(acc.extend(found, rows, docs, RULE | {"restated_row_decides": False}).row(0, named=True)["desempates"]) == []
    # the quarter alone restated so that it closes with the year to date: the quarter alone was the wrong row
    fixed_alone = _row(n2, "2025-04-01", 3_043_934_000.0, order="PENÚLTIMO", end="2025-06-30")
    r = acc.extend(found, pl.DataFrame(FIRST + SECOND + [twin, fixed_alone], schema_overrides={"equity_column": pl.String}), docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2026-06-30", acc.ALONE_WRONG, n2]] and json.loads(r["mesmo_isolado"]) == []
    # both restated in the same document: nothing is proven on that date; a document filed before the ITR does not count
    r = acc.extend(found, pl.DataFrame(FIRST + SECOND + [fixed, fixed_alone], schema_overrides={"equity_column": pl.String}), docs, RULE).row(0, named=True)
    assert [v[1] for v in json.loads(r["desempates"])] == [acc.INCONCLUSIVE, acc.INCONCLUSIVE]
    early = docs.with_columns(pl.when(pl.col("document_key") == n2).then(pl.lit("2025-06-30")).otherwise(pl.col("filing_date")).alias("filing_date"))
    assert json.loads(acc.extend(found, rows, early, RULE).row(0, named=True)["desempates"]) == []
    # the verdicts of the next ITR and of the restated row come by date
    third = [_row(Q3, "2025-07-01", -500_000_000.0), _row(Q3, "2025-01-01", -900_000_000.0)]
    r = acc.extend(_found(FIRST + SECOND + third), rows, docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2025-09-30", acc.INCONCLUSIVE, Q3], ["2026-06-30", acc.ACCUMULATED_WRONG, n2]]



# 004448 in the first quarter of 2026, consolidated net income (R$; conference of 09/12/2026, part K): +1,403,811 thousand in the ITR of the
# first quarter; the ITR of the second quarter brings six months of -3,222,887 thousand and a quarter alone of -1,819,520 thousand, which
# imply -1,403,367 thousand. The rows of the third quarter and of the next year in these tests are made up to exercise each verdict.
K1, K2, K3 = _key("2026-03-31", 1, 11), _key("2026-06-30", 1, 12), _key("2026-09-30", 1, 13)
K_FIRST = [_row(K1, "2026-01-01", 1_403_811_000.0)]
K_SECOND = [_row(K2, "2026-04-01", -1_819_520_000.0), _row(K2, "2026-01-01", -3_222_887_000.0)]


def _first(rows, rule=RULE, extra=(), filed=None):
    docs = pl.DataFrame([_doc(k) | ({"filing_date": filed[k]} if k in (filed or {}) else {}) for k in sorted({r["document_key"] for r in rows} | set(extra))])
    return acc.first_quarter(pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}), docs, rule)


def test_a_first_quarter_the_next_itr_contradicts_is_listed_from_the_filing_of_the_next_itr():
    found = _first(K_FIRST + K_SECOND, filed={K1: "2026-05-14", K2: "2026-08-13"})
    assert found.height == 1
    r = found.row(0, named=True)
    assert r["canonical_id"] == K_FIRST[0]["canonical_id"] and r["document_key"] == K1 and r["documento_seguinte"] == K2 and r["caso"] == acc.MIRROR
    assert r["implicado"] == -1_403_367_000.0 and r["desde"] == "2026-08-13" and r["fim_seguinte"] == "2026-06-30" and json.loads(r["desempates"]) == []
    assert r["acumulado_canonical_id"] == K_SECOND[1]["canonical_id"] and r["isolado_canonical_id"] == K_SECOND[0]["canonical_id"]
    # the section of the guard; without the frame the guard is the one of before, with its version
    guard = acc.guard(_found(K_FIRST + K_SECOND), RULE, found)
    assert guard["contradicted"] == {} and guard["first_quarter"] == [{
        "case": acc.MIRROR, "first_quarter": K_FIRST[0]["canonical_id"], "document_key": K1, "next_itr": K2, "since": "2026-08-13",
        "year_to_date": K_SECOND[1]["canonical_id"], "quarter_alone": K_SECOND[0]["canonical_id"], "verdicts": [], "same_first_quarter": [],
        "same_year_to_date": [], "same_quarter_alone": [],
        # for the quarterly cell of the first quarter itself (decision of 09/12/2026, card "Trocar pelo implícito, com marca")
        "end_date": "2026-03-31", "implied": "-1403367000", "first_quarter_values": {K_FIRST[0]["canonical_id"]: "1403811000"}}]
    before = acc.guard(_found(K_FIRST + K_SECOND), RULE)
    assert "first_quarter" not in before and before["version"] != guard["version"] != acc.guard(_found(K_FIRST + K_SECOND), RULE, found.clear())["version"]
    # a first-quarter document filed after the next ITR (a later version): the contradiction starts when both are known
    assert _first(K_FIRST + K_SECOND, filed={K1: "2026-09-01", K2: "2026-08-13"})["desde"].to_list() == ["2026-09-01"]
    assert _first(K_FIRST + K_SECOND, filed={K2: None}).height == 0  # a next ITR without a filing date is not a proof
    # every version of the next ITR is a pair of its own; the one that closes with the first quarter is not listed
    v2 = _key("2026-06-30", 2, 14)
    closes = [_row(v2, "2026-04-01", -1_819_520_000.0), _row(v2, "2026-01-01", -415_709_000.0)]
    assert _first(K_FIRST + K_SECOND + closes)["documento_seguinte"].to_list() == [K2]
    repeats = [_row(v2, "2026-04-01", -1_819_520_000.0), _row(v2, "2026-01-01", -3_222_887_000.0)]
    assert _first(K_FIRST + K_SECOND + repeats)["documento_seguinte"].to_list() == [K2, v2]
    # a thousand times apart, and a fiscal year that does not start in January: the first quarter is the window, not the calendar
    a, b = _key("2022-09-30", 1, 1), _key("2022-12-31", 1, 2)
    rows = [_row(a, "2022-07-01", -6_441_099_000.0, code="3.05"), _row(b, "2022-10-01", -3_000_000.0, code="3.05"), _row(b, "2022-07-01", -9_441_099.0, code="3.05")]
    assert _first(rows)["caso"].to_list() == [acc.FACTOR]


def test_a_first_quarter_that_closes_or_differs_otherwise_is_not_listed():
    second = lambda six: [_row(K2, "2026-04-01", -1_819_520_000.0), _row(K2, "2026-01-01", six)]
    assert _first(K_FIRST + second(-415_709_000.0)).height == 0  # coherent
    assert _first(K_FIRST + second(-3_500_000_000.0)).height == 0  # opposite sign but 20% away from the mirror
    assert _first(K_FIRST + second(-200_000_000.0)).height == 0  # same sign, 15% apart: an ordinary difference
    assert _first(K_FIRST + second(12_218_590_000.0)).height == 0  # ten times is not the rule
    small = [_row(K1, "2026-01-01", 400_000.0), _row(K2, "2026-04-01", -100_000.0), _row(K2, "2026-01-01", -500_000.0)]
    assert _first(small).height == 0  # the difference does not pass the floor
    assert _first(K_SECOND, extra=[K1]).height == 0 and _first(K_FIRST).height == 0  # without one of the two documents there is nothing to compare
    assert _first([_row(K1, "2026-01-01", 1_403_811_000.0, consolidated=False)] + K_SECOND).height == 0  # the scopes are not mixed
    # the second quarter is not a first quarter: its document has a longer year to date (the rule of the document itself answers for it)
    assert _first(FIRST + SECOND).height == 0 and _found(FIRST + SECOND).height == 1
    assert _found(K_FIRST + K_SECOND).height == 0  # and the first quarter of 004448 in 2026 is not seen by that rule


def test_the_itr_of_the_third_quarter_says_which_side_is_wrong_by_filing_date():
    third = lambda key, alone, nine: [_row(key, "2026-07-01", alone), _row(key, "2026-01-01", nine)]
    verdicts = lambda rows, **k: json.loads(_first(K_FIRST + K_SECOND + rows, **k).row(0, named=True)["desempates"])
    # nine months minus the third quarter alone give the six months of the next ITR: the first quarter was the wrong row
    assert verdicts(third(K3, -500_000_000.0, -3_722_887_000.0)) == [["2026-09-30", acc.FIRST_WRONG, K3]]
    # they give the first quarter filed plus the second quarter alone (-415,709 thousand): the next ITR was wrong
    assert verdicts(third(K3, -500_000_000.0, -915_709_000.0)) == [["2026-09-30", acc.NEXT_WRONG, K3]]
    assert verdicts(third(K3, -500_000_000.0, -2_000_000_000.0)) == [["2026-09-30", acc.INCONCLUSIVE, K3]]
    assert verdicts([]) == [] and verdicts([_row(K3, "2026-01-01", -3_722_887_000.0)]) == []  # no ITR of the third quarter, or one without its quarter alone
    v2 = _key("2026-09-30", 2, 15)
    both = third(K3, -500_000_000.0, -2_000_000_000.0) + third(v2, -500_000_000.0, -3_722_887_000.0)
    assert verdicts(both, filed={K3: "2026-11-13", v2: "2027-01-20"}) == [["2026-11-13", acc.INCONCLUSIVE, K3], ["2027-01-20", acc.FIRST_WRONG, v2]]
    assert verdicts(both, filed={K3: "2026-11-13", v2: None}) == [["2026-11-13", acc.INCONCLUSIVE, K3]]


def test_the_rows_that_repeat_the_first_quarter_are_listed_and_a_restated_row_decides():
    n1, n2 = _key("2027-03-31", 1, 21), _key("2027-06-30", 1, 22)
    docs = pl.DataFrame([_doc(k) for k in (K1, K2, K3, n1, n2)])
    frame = lambda rows: pl.DataFrame(K_FIRST + K_SECOND + rows, schema_overrides={"equity_column": pl.String})
    comparative = lambda key, start, value, end: _row(key, start, value, order="PENÚLTIMO", end=end)
    found = _first(K_FIRST + K_SECOND)
    # the ITR of the first quarter of the next year repeats the wrong first quarter in its comparative column, and the one of the second
    # quarter repeats the two rows of the next ITR: other canonical_id, the same numbers
    twin = comparative(n1, "2026-01-01", 1_403_811_000.0, "2026-03-31")
    six, two = comparative(n2, "2026-01-01", -3_222_887_000.0, "2026-06-30"), comparative(n2, "2026-04-01", -1_819_520_000.0, "2026-06-30")
    other = [_row(n1, "2027-01-01", 5.0), comparative(n1, "2026-01-01", 1_403_811_000.0, "2026-03-31") | {"account_code": "3.05", "canonical_id": "x"}]
    r = acc.extend_first(found, frame([twin, six, two] + other), docs, RULE).row(0, named=True)
    assert json.loads(r["mesmo_primeiro"]) == [twin["canonical_id"]] and json.loads(r["mesmo_acumulado"]) == [six["canonical_id"]]
    assert json.loads(r["mesmo_isolado"]) == [two["canonical_id"]] and json.loads(r["desempates"]) == []  # a row that repeats the number proves nothing
    entry = acc.guard(_found(K_FIRST + K_SECOND), RULE, acc.extend_first(found, frame([twin, six, two]), docs, RULE))["first_quarter"][0]
    assert entry["same_first_quarter"] == [twin["canonical_id"]] and entry["same_year_to_date"] == [six["canonical_id"]] and entry["same_quarter_alone"] == [two["canonical_id"]]
    # each row that brings the wrong number, with its own value: the quarterly cell that reads it trades it for the implied one
    assert entry["first_quarter_values"] == {K_FIRST[0]["canonical_id"]: "1403811000", twin["canonical_id"]: "1403811000"} and entry["implied"] == "-1403367000"
    near = comparative(n1, "2026-01-01", 1_403_900_000.0, "2026-03-31")
    entry = acc.guard(_found(K_FIRST + K_SECOND), RULE, acc.extend_first(found, frame([near]), docs, RULE))["first_quarter"][0]
    assert entry["first_quarter_values"] == {K_FIRST[0]["canonical_id"]: "1403811000", near["canonical_id"]: "1403900000"}
    # the comparative of the next year brings the first quarter restated to what the next ITR implies: the first quarter was the wrong row
    fixed = comparative(n1, "2026-01-01", -1_403_000_000.0, "2026-03-31")
    r = acc.extend_first(found, frame([fixed]), docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2027-03-31", acc.FIRST_WRONG, n1]] and json.loads(r["mesmo_primeiro"]) == []
    assert json.loads(acc.extend_first(found, frame([fixed]), docs, RULE | {"restated_row_decides": False}).row(0, named=True)["desempates"]) == []
    # the two rows of the next ITR restated in one later document so that they close with the first quarter: the next ITR was wrong. Each row
    # alone, against the old one, would not close (a document in another scale is restated whole)
    six_fixed, two_fixed = comparative(n2, "2026-01-01", 2_403_811_000.0, "2026-06-30"), comparative(n2, "2026-04-01", 1_000_000_000.0, "2026-06-30")
    r = acc.extend_first(found, frame([six_fixed, two_fixed]), docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2027-06-30", acc.NEXT_WRONG, n2]] and json.loads(r["mesmo_acumulado"]) == [] == json.loads(r["mesmo_isolado"])
    # only the six months restated, read with the quarter alone of the next ITR itself
    r = acc.extend_first(found, frame([comparative(n2, "2026-01-01", -415_709_000.0, "2026-06-30"), two]), docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2027-06-30", acc.NEXT_WRONG, n2]]
    # a document filed before does not count; the verdicts of the third quarter and of the restated rows come by date
    early = docs.with_columns(pl.when(pl.col("document_key") == n1).then(pl.lit("2026-03-31")).otherwise(pl.col("filing_date")).alias("filing_date"))
    assert json.loads(acc.extend_first(found, frame([fixed]), early, RULE).row(0, named=True)["desempates"]) == []
    third = [_row(K3, "2026-07-01", -500_000_000.0), _row(K3, "2026-01-01", -3_722_887_000.0)]
    r = acc.extend_first(_first(K_FIRST + K_SECOND + third), frame([six_fixed, two_fixed]), docs, RULE).row(0, named=True)
    assert json.loads(r["desempates"]) == [["2026-09-30", acc.FIRST_WRONG, K3], ["2027-06-30", acc.NEXT_WRONG, n2]]
    # the state of the receipt: the last verdict, but nothing is proven when the verdicts name both sides (025704 in 2020)
    assert acc.first_quarter_state(json.loads(r["desempates"])) == acc.INCONCLUSIVE and acc.first_quarter_state([]) == "sem_desempate"
    assert acc.first_quarter_state([["2026-11-13", acc.INCONCLUSIVE, K3], ["2027-01-20", acc.FIRST_WRONG, "v2"]]) == acc.FIRST_WRONG


def test_the_preparation_writes_the_first_quarter_section_in_both_views(tmp_path):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    n1 = _key("2027-03-31", 1, 21)
    rows = K_FIRST + K_SECOND + [_row(K3, "2026-07-01", -500_000_000.0), _row(K3, "2026-01-01", -3_722_887_000.0),
                                 _row(n1, "2026-01-01", 1_403_811_000.0, order="PENÚLTIMO", end="2026-03-31")]
    for suffix in update.VARIANTS.values():
        for stage in update.STAGES:
            pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(run.base / f"{stage}_candidate_accounts_v17{suffix}.parquet")
    pl.DataFrame([_doc(k) for k in (K1, K2, K3, n1)]).write_parquet(tmp_path / update.DOCUMENTS)
    pl.DataFrame([_doc(k) for k in (K1, K2, K3, n1)]).write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    (tmp_path / update.ACCUMULATED).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"]["primeiro_trimestre"] == {"pares": 1, "documentos": 1, "companhias": 1, "por_caso": {acc.MIRROR: 1},
                                                                         "linhas_repetidas": 1, "por_desempate": {acc.FIRST_WRONG: 1}}
    assert pl.read_csv(inputs / "primeiros_trimestres_contraditados.csv").height == 1
    from marketdata.services.accepted_quarters import validate_accepted_settings
    for name in update.CONTRACTS:
        for target in (inputs / name, inputs / update._restated_name(name)):
            contract = json.loads(target.read_text("utf8"))["accepted_quarters"]
            guard = contract["accumulated_contradiction_guard"]
            assert [e["first_quarter"] for e in guard["first_quarter"]] == [K_FIRST[0]["canonical_id"]] and guard["first_quarter"][0]["verdicts"] == [["2026-09-30", acc.FIRST_WRONG, K3]]
            # what the quarterly cell of the first quarter takes with that verdict, in the shape the accepted quarters check
            assert guard["first_quarter"][0]["implied"] == "-1403367000" and guard["first_quarter"][0]["end_date"] == "2026-03-31"
            from marketdata.services.accepted_quarters import _implied_ok
            assert _implied_ok(guard["first_quarter"][0])
            assert guard["version"] == receipt["contratos"][name]["acumulado_contraditado"]
            assert validate_accepted_settings({**contract, "schema_version": 1, "mode": "accepted_observation_quarters"})  # the engine accepts what the preparation writes
    # with the key off the guard has no section and nothing is written
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE | {"first_quarter": False}), encoding="utf8")
    (inputs / "primeiros_trimestres_contraditados.csv").unlink()
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert "primeiro_trimestre" not in receipt["acumulados_contraditados"] and not (inputs / "primeiros_trimestres_contraditados.csv").exists()
    assert "first_quarter" not in json.loads((inputs / update.CONTRACTS[0]).read_text("utf8"))["accepted_quarters"]["accumulated_contradiction_guard"]


def test_veredito_inconclusivo_nao_apaga_a_prova_anterior():
    """004820 em 2019 (conferência K2): o 1T refeito provou o erro em 07/08 e o ITR do 3T, em 14/11, não fechou com nenhum dos dois."""
    from marketdata.services import accepted_quarters as aq
    prova, nada, outro = ["2019-08-07", "first_quarter_wrong", "d1"], ["2019-11-14", "inconclusive", "d2"], ["2020-03-01", "next_document_wrong", "d3"]
    assert acc.first_quarter_state([prova, nada]) == "first_quarter_wrong"
    assert acc.first_quarter_state([nada]) == "inconclusive" and acc.first_quarter_state([prova, nada, outro]) == "inconclusive"
    entry = {"verdicts": [prova, nada, outro]}
    assert aq._first_quarter_state(entry, "2019-08-06")[0] == aq.UNDECIDED
    assert aq._first_quarter_state(entry, "2019-12-31")[0] == "first_quarter_wrong"
    assert aq._first_quarter_state(entry, "2020-12-31")[0] == "inconclusive"
    assert aq._first_quarter_state({"verdicts": [nada]}, "2020-12-31")[0] == "inconclusive"


def _run_with_tables(tmp_path, rows):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    for suffix in update.VARIANTS.values():
        for stage in update.STAGES:
            pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(run.base / f"{stage}_candidate_accounts_v17{suffix}.parquet")
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    (tmp_path / update.ACCUMULATED).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    return run, inputs


def test_a_version_only_the_restated_list_has_is_read_by_the_guard(tmp_path):
    """020036, ITR of March 2022 (conferences K and I2 of 09/12/2026): the first version (114676, 10/05/2022) was replaced on 27/05/2022, before the
    first formation, so the version selection left it out of the point-in-time list; only the restated list has it, with its filing date."""
    from marketdata.live import update

    run, inputs = _run_with_tables(tmp_path, FIRST + SECOND)
    pl.DataFrame([_doc(Q1)]).write_parquet(tmp_path / update.DOCUMENTS)  # the point-in-time list without the second quarter
    with pytest.raises(ValueError, match="lista reapresentada"):  # without the restated list the guard would not see the version: refused
        update._revenue_breaks(run, {}, [], inputs)
    pl.DataFrame([_doc(Q1), _doc(Q2) | {"filing_date": "2025-08-14"}]).write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"]["linhas"] == 1 and receipt["acumulados_contraditados"]["documentos"] == 1
    assert set(pl.read_csv(inputs / "acumulados_contraditados.csv")["document_key"]) == {Q2}
    # a version in both lists is the point-in-time row
    both = update.with_restated_versions(pl.DataFrame([_doc(Q1) | {"filing_date": "pit"}]), tmp_path / update.DOCUMENTS_RESTATED)
    assert both["document_key"].to_list() == [Q1, Q2] and both["filing_date"].to_list() == ["pit", "2025-08-14"]


def test_a_vintage_guard_reads_its_own_tables_and_restated_list(tmp_path, monkeypatch):
    """A vintage (rodada 2) used the v17 tables, without the new documents, and no restated list: now the files its configurations read (10/12/2026)."""
    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run, inputs = _run_with_tables(tmp_path, FIRST)  # the base tables of v17 do not have the second quarter
    run.configs.mkdir(parents=True)
    own = tmp_path / "safra"
    own.mkdir()
    stages = []
    for variant in update.VARIANTS:
        for stage in update.STAGES:
            path = own / f"{variant}_{stage}.parquet"
            pl.DataFrame(FIRST + SECOND, schema_overrides={"equity_column": pl.String}).write_parquet(path)
            stages.append((variant, {"name": stage, "accounts": str(path)}))
    pl.DataFrame([_doc(Q1)]).write_parquet(own / "documentos.parquet")
    pl.DataFrame([_doc(Q1), _doc(Q2)]).write_parquet(own / "documentos_reapresentado.parquet")
    for variant, name, documents in (("pit", "run_pit", "documentos.parquet"), ("restated", "run_restated", "documentos_reapresentado.parquet")):
        run.config(name).write_text(json.dumps({"documents": str(own / documents), "stages": [s for v, s in stages if v == variant],
                                                "contract": str(inputs / update.CONTRACTS[0 if variant == "pit" else 1])}),
                                    encoding="utf8")
    receipt = update._vintage_breaks(run, inputs)
    assert receipt["acumulados_contraditados"]["linhas"] == 1
    assert set(pl.read_csv(inputs / "acumulados_contraditados.csv")["document_key"]) == {Q2}


def _curated_rule(row, rule_id, action="restrict", evidence="2026-11-13", **more):
    """A curated rule (versionado/live/regras_curadas.json) for one row of ``_row``, with the selectors of marketdata/services/accounting_controls.py."""
    _, _, _, version, _ = row["document_key"].split("|")
    match = {k: row[k] for k in acc.SELECTORS if k != "filing_version"} | {"filing_version": int(version), "canonical_id": row["canonical_id"]}
    return {"rule_id": rule_id, "match": match, "action": action, "review_status": "approved", "reason": "r", "source_url": "u", "source_sha256": "s",
            "source_location": "l", "evidence_available_date": evidence, "review_date": "2026-12-10", "category": "c",
            "expected_normalized_value": str(row["analytic_value"])} | more


def test_a_row_a_curated_rule_empties_neither_contradicts_nor_decides(tmp_path):
    """004448, ITR 3T26 (document 162721; conference P5c of 10/12/2026): the consolidated income statement of the nine months and of the third
    quarter, restricted because the DVA of the same document contradicts it, still decided the first quarter in the guard, which read the rows
    before the controls. Decision of the researcher of 11/12/2026 ("Pode corrigir a trava"): the guard reads the rows as the controls leave them."""
    third = [_row(K3, "2026-07-01", -500_000_000.0), _row(K3, "2026-01-01", -3_722_887_000.0)]
    rows = K_FIRST + K_SECOND + third
    tables = []
    for i in range(2):
        tables.append(tmp_path / f"t{i}.parquet")
        pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(tables[-1])
    docs = pl.DataFrame([_doc(k) | {"filing_date": {K1: "2026-05-14", K2: "2026-08-13", K3: "2026-11-13"}[k]} for k in (K1, K2, K3)])
    rules = [_curated_rule(third[0], "a"), _curated_rule(third[1], "b")]
    found = acc.curated(tables, docs, rules, RULE)
    assert found["canonical_id"].to_list() == sorted(r["canonical_id"] for r in third) and found["applies"].all() and found["after"].is_null().all()
    frame = pl.DataFrame(rows, schema_overrides={"equity_column": pl.String})
    verdicts = lambda f: json.loads(acc.first_quarter(f, docs, RULE).row(0, named=True)["desempates"])
    assert verdicts(frame) == [["2026-11-13", acc.FIRST_WRONG, K3]]  # before: the restricted document decided
    assert verdicts(acc.apply_curated(frame, found)) == []  # now the pair waits for another proof
    # a rule whose evidence came after the filing is listed and not applied: the row was read as filed until then
    late = acc.curated(tables, docs, [_curated_rule(third[1], "b", evidence="2026-12-01")], RULE)
    assert late["applies"].to_list() == [False] and acc.apply_curated(frame, late).height == frame.height
    # a rule that corrects gives the corrected value; one whose expected value is not the row's empties it, as the controls do
    fixed = acc.curated(tables, docs, [_curated_rule(third[1], "c", action="correct", corrected_value="-3722887000.5")], RULE)
    assert acc.apply_curated(frame, fixed).filter(pl.col("canonical_id") == third[1]["canonical_id"])["analytic_value"].to_list() == [-3_722_887_000.5]
    wrong = acc.curated(tables, docs, [_curated_rule(third[1], "d", action="correct", corrected_value="1", expected_normalized_value="7")], RULE)
    assert wrong["after"].to_list() == [None]
    # two rules on one row empty it; a rule of another statement, a pending one, or another row's selectors reach nothing
    assert acc.curated(tables, docs, [_curated_rule(third[1], "e", action="correct", factor="2"), _curated_rule(third[1], "f", action="correct", factor="3")],
                       RULE)["after"].to_list() == [None, None]
    other = _curated_rule(third[1], "g") | {"review_status": "pending"}
    moved = _curated_rule(third[1], "h")
    moved["match"] = moved["match"] | {"filing_version": 2}
    assert acc.curated(tables, docs, [other, moved], RULE).height == 0
    # a row without a value is left empty, as the controls do
    empty = [dict(third[1], analytic_value=None)]
    pl.DataFrame(K_FIRST + K_SECOND + [third[0]] + empty, schema_overrides={"equity_column": pl.String, "analytic_value": pl.Float64}).write_parquet(tables[0])
    assert acc.curated(tables[:1], docs, [_curated_rule(third[1], "i", action="correct", factor="2")], RULE)["after"].to_list() == [None]


def test_the_preparation_reads_the_curated_rules_first_only_with_the_key(tmp_path):
    from marketdata.live import update, vintage

    third = [_row(K3, "2026-07-01", -500_000_000.0), _row(K3, "2026-01-01", -3_722_887_000.0)]
    run, inputs = _run_with_tables(tmp_path, K_FIRST + K_SECOND + third)
    docs = pl.DataFrame([_doc(k) | {"filing_date": {K1: "2026-05-14", K2: "2026-08-13", K3: "2026-11-13"}[k]} for k in (K1, K2, K3)])
    docs.write_parquet(tmp_path / update.DOCUMENTS)
    docs.write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [_curated_rule(third[0], "a"), _curated_rule(third[1], "b")]}), encoding="utf8")
    (tmp_path / vintage.CATALOG).parent.mkdir(parents=True, exist_ok=True)
    state = lambda receipt: receipt["acumulados_contraditados"]["primeiro_trimestre"]["por_desempate"]
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert state(receipt) == {acc.FIRST_WRONG: 1} and "regras_curadas" not in receipt["acumulados_contraditados"]
    assert not (inputs / "acumulado_linhas_com_regra_curada.csv").exists()
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE | {"curated_rules_first": True}), encoding="utf8")
    with pytest.raises(ValueError, match="catálogo da v17"):  # the live rules alone would bring back what the catalog corrects
        update._revenue_breaks(run, {}, [], inputs)
    zero = _curated_rule(K_FIRST[0], "MECHANICAL_ZERO_WINDOW_x", action="mark_not_reported_window", evidence="2026-05-14")
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": [zero]}), encoding="utf8")
    assert [r["rule_id"] for r in update._curated_rules(tmp_path)] == ["MECHANICAL_ZERO_WINDOW_x", "a", "b"]  # the policy of the controls has the key
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": []}), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert state(receipt) == {"sem_desempate": 1}
    assert receipt["acumulados_contraditados"]["regras_curadas"] == {"linhas": 2, "aplicadas": 2, "vazias": 2, "prova_depois_da_entrega": 0}
    assert pl.read_csv(inputs / "acumulado_linhas_com_regra_curada.csv").height == 2
    with pytest.raises(ValueError, match="curated_rules_first"):
        acc.validate(RULE | {"curated_rules_first": "sim"})


def test_the_dva_of_the_first_quarter_document_decides_a_pair_left_without_a_side(tmp_path):
    """004448 in 1T26 (conferences P5b and P6): without the ITR of the third quarter (restricted), the pair had no verdict and the restated cell went
    back to the first quarter filed (+1,403.8 million). Decision of the researcher of 11/12/2026 (card "DVA do mesmo ITR desempata")."""
    from marketdata.services import accepted_quarters as aq

    rule = RULE | {"dva_decides": {"3.11": "7.08.04"}}
    docs = pl.DataFrame([_doc(k) | {"filing_date": {K1: "2026-05-14", K2: "2026-08-13"}[k]} for k in (K1, K2)])
    found = acc.extend_first(_first(K_FIRST + K_SECOND, filed={K1: "2026-05-14", K2: "2026-08-13"}), pl.DataFrame(schema={"canonical_id": pl.String}).pipe(
        lambda _: acc.company_rows([], _first(K_FIRST + K_SECOND), rule)), docs, rule)
    dva = lambda value, code="7.08.04", consolidated=True: _row(K1, "2026-01-01", value, code=code, statement="DVA", consolidated=consolidated)
    table = tmp_path / "t.parquet"
    pl.DataFrame(K_FIRST + K_SECOND + [dva(-1_403_000_000.0), dva(5.0, code="7.08.01")], schema_overrides={"equity_column": pl.String}).write_parquet(table)
    rows = acc.dva_rows([table], found, rule)
    assert rows["account_code"].to_list() == ["7.08.04"]
    decided = acc.dva_decides(found, rows, docs, rule)
    assert json.loads(decided["desempate_dva"][0]) == ["2026-08-13", acc.FIRST_WRONG, K1]  # the DVA brings what the next ITR implies; dated at since
    guard = acc.guard(_found(K_FIRST + K_SECOND), rule, decided)
    entry = guard["first_quarter"][0]
    assert entry["dva_verdict"] == ["2026-08-13", acc.FIRST_WRONG, K1]
    assert aq._first_quarter_state(entry, "2026-08-13") == (acc.FIRST_WRONG, [["2026-08-13", acc.FIRST_WRONG, K1]])
    # a later document that proves a side wins over the DVA
    later = entry | {"verdicts": [["2026-11-13", acc.NEXT_WRONG, K3]]}
    assert aq._first_quarter_state(later, "2026-11-13")[0] == acc.NEXT_WRONG and aq._first_quarter_state(later, "2026-10-01")[0] == acc.FIRST_WRONG
    # the DVA with the first quarter filed may repeat the error of its document (021067 v1-v3, P6c): nothing; far from both, or two rows that disagree: nothing
    assert acc.dva_decides(found, acc.dva_rows([_write(tmp_path, [dva(1_403_811_000.0)])], found, rule), docs, rule)["desempate_dva"].to_list() == ["null"]
    assert acc.dva_decides(found, acc.dva_rows([_write(tmp_path, [dva(100.0e6)])], found, rule), docs, rule)["desempate_dva"].to_list() == ["null"]
    two = [dva(1_403_811_000.0), dict(dva(-1_403_000_000.0), canonical_id="outra")]
    assert acc.dva_decides(found, acc.dva_rows([_write(tmp_path, two)], found, rule), docs, rule)["desempate_dva"].to_list() == ["null"]
    # the individual DVA does not decide a consolidated pair; without the key the guard is the one of before
    assert acc.dva_decides(found, acc.dva_rows([_write(tmp_path, [dva(-1_403_000_000.0, consolidated=False)])], found, rule), docs, rule)["desempate_dva"].to_list() == ["null"]
    assert "dva_verdict" not in acc.guard(_found(K_FIRST + K_SECOND), RULE, found)["first_quarter"][0]
    with pytest.raises(ValueError, match="dva_decides"):
        acc.validate(RULE | {"dva_decides": ["3.11"]})


def _write(tmp_path, rows):
    path = tmp_path / f"w{len(list(tmp_path.glob('w*.parquet')))}.parquet"
    pl.DataFrame(K_FIRST + K_SECOND + rows, schema_overrides={"equity_column": pl.String}).write_parquet(path)
    return path


def test_the_preparation_writes_the_dva_verdict_with_the_rows_as_the_controls_leave_them(tmp_path, monkeypatch):
    """The account tables do not keep 7.08.04 (conference P6b): the guard reads it from the released rows of every version (decision of 11/12/2026,
    card "Trava lê dos documentos liberados")."""
    from marketdata.live import update, vintage

    dva = _row(K1, "2026-01-01", -1_403_000_000.0, code="7.08.04", statement="DVA")
    run, inputs = _run_with_tables(tmp_path, K_FIRST + K_SECOND)
    released = tmp_path / "data/research/round9/x/accounting_released"
    released.mkdir(parents=True)
    pl.DataFrame([{k: v for k, v in dva.items() if k != "document_key"} | {"filing_version": 1, "document_type": "ITR"}],
                 schema_overrides={"equity_column": pl.String}).write_parquet(released / "a.parquet")
    monkeypatch.setattr(update, "RELEASED_FILES", 1)
    docs = pl.DataFrame([_doc(k) | {"filing_date": {K1: "2026-05-14", K2: "2026-08-13"}[k]} for k in (K1, K2)])
    docs.write_parquet(tmp_path / update.DOCUMENTS)
    docs.write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE | {"dva_decides": {"3.11": "7.08.04"}}), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"]["primeiro_trimestre"]["desempate_pela_dva"] == {acc.FIRST_WRONG: 1}
    assert receipt["acumulados_contraditados"]["primeiro_trimestre"]["linhas_da_dva"] == 1
    assert receipt["acumulados_contraditados"]["primeiro_trimestre"]["pares_sem_dva_na_fonte"] == 0
    guard = json.loads((inputs / update.CONTRACTS[0]).read_text("utf8"))["accepted_quarters"]["accumulated_contradiction_guard"]
    assert guard["first_quarter"][0]["dva_verdict"] == ["2026-08-13", acc.FIRST_WRONG, K1]
    # a curated rule that empties the DVA row takes the verdict away
    (tmp_path / vintage.CATALOG).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": [_curated_rule(dva, "x", evidence="2026-05-14")]}), encoding="utf8")
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(RULE | {"dva_decides": {"3.11": "7.08.04"}, "curated_rules_first": True}), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["acumulados_contraditados"]["primeiro_trimestre"]["desempate_pela_dva"] == {"sem_dva": 1}


def test_the_dva_verdict_of_the_result_extends_to_the_other_accounts_of_the_same_pair(tmp_path):
    """Decision of 11/12/2026 (card "Estender o veredito do lucro"): in 004448 1T26 the income before taxes and the operating result had the same
    sign flip as the result, and the DVA only brings the result (conference P6b)."""
    rule = RULE | {"dva_decides": {"3.11": "7.08.04"}, "dva_extends_to_pair": True}
    other = [_row(K1, "2026-01-01", 1_403_811_000.0, code="3.09"), _row(K2, "2026-04-01", -1_819_520_000.0, code="3.09"),
             _row(K2, "2026-01-01", -3_222_887_000.0, code="3.09"),
             _row(K1, "2026-01-01", 1_403_811_000.0, code="3.07"), _row(K2, "2026-04-01", -1_819_520_000.0, code="3.07"),
             _row(K2, "2026-01-01", -3_222_887_000.0, code="3.07")]
    rows = K_FIRST + K_SECOND + other
    docs = pl.DataFrame([_doc(k) | {"filing_date": {K1: "2026-05-14", K2: "2026-08-13"}[k]} for k in (K1, K2)])
    found = _first(rows, filed={K1: "2026-05-14", K2: "2026-08-13"})
    assert sorted(found["account_code"].to_list()) == ["3.07", "3.09", "3.11"]
    table = _write(tmp_path, other + [_row(K1, "2026-01-01", -1_403_000_000.0, code="7.08.04", statement="DVA")])
    decided = acc.dva_decides(found, acc.dva_rows([table], found, rule), docs, rule)
    assert {r["account_code"]: json.loads(r["desempate_dva"]) for r in decided.iter_rows(named=True)} == {
        "3.11": ["2026-08-13", acc.FIRST_WRONG, K1], "3.09": ["2026-08-13", acc.FIRST_WRONG, K1], "3.07": ["2026-08-13", acc.FIRST_WRONG, K1]}
    # without the key only the result; another case (a thousand times apart) does not follow
    assert {r["account_code"]: json.loads(r["desempate_dva"]) for r in acc.dva_decides(found, acc.dva_rows([table], found, rule), docs,
                                                                                         RULE | {"dva_decides": {"3.11": "7.08.04"}}).iter_rows(named=True)}["3.09"] is None
    assert acc.dva_decides(found.with_columns(pl.when(pl.col("account_code") == "3.09").then(pl.lit(acc.FACTOR)).otherwise(pl.col("caso")).alias("caso")),
                           acc.dva_rows([table], found, rule), docs, rule).filter(pl.col("account_code") == "3.09")["desempate_dva"].to_list() == ["null"]
