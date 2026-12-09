"""Year to date of the ITR contradicted by its own document (marketdata/live/accumulated.py, 09/12/2026): the list the preparation writes."""
import json

import polars as pl
import pytest

from marketdata.live import accumulated as acc

RULE = {"version": "r", "decisao": "teste", "statements": ["DRE"], "mirror_tolerance": 0.05, "factor": 1000, "factor_tolerance": 0.05, "floor": 1_000_000.0,
        "confirm_tolerance": 0.05, "restated_row_decides": True}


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
                {"confirm_tolerance": 0.5}, {"restated_row_decides": "sim"}):
        with pytest.raises(ValueError):
            acc.validate(RULE | bad)
    with pytest.raises(ValueError):  # the rule file before the tie-break
        acc.validate({k: v for k, v in RULE.items() if k != "confirm_tolerance"})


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
                                                   "por_desempate": {"sem_itr_seguinte": 2}}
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

