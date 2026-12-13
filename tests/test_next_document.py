"""The route conflict decided by the later document, in the restated view (marketdata/live/next_document.py and the key route_conflict_next_document
of marketdata/services/accepted_quarters.py; decision of the researcher of 13/12/2026, card "O documento seguinte desempata")."""
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import next_document as nd
from marketdata.services import accepted_quarters as aq
from marketdata.services.analytical_contract import apply_contract

from test_accepted_quarters import fixture, last
from test_live_accumulated import RULE as ACC_RULE, _doc, _key, _row

RULE = {"version": "desempate-teste", "decisao": "teste", "views": ["reapresentado"], "confirm_tolerance": 0.05}


# --- the decision in the accepted quarters --------------------------------------------------------------------------------------------------

def _conflict(mode="accepted_series_complete", witness="110", filed="2023-08-01", source="W", row_value="95", rows=True, rule=True):
    # quarters of the fixture: 2022-12-31 = -10, 2023-03-31 = 0, 2023-06-30 = 30, 2023-09-30 = 40 (sum 60; current year 70, prior year -10)
    # accumulated route = annual 2022 (100) + nine months of 2023 (70) - nine months of 2022 (95) = 75. The current leg agrees (70 x 70); the prior
    # one does not: the nine months of 2022 are 95 by the accumulated route and 100 - (-10) = 110 by the sum
    rows_, c = fixture()
    c["accepted_quarters"]["mode"] = mode
    c["accepted_quarters"]["route_conflict_accumulated"] = {"version": "conflito-teste"}
    if rule:
        c["accepted_quarters"]["route_conflict_next_document"] = {"version": "g", "views": ["reapresentado"], "confirm_tolerance": 0.05,
                                                                  "rows": {"yp": [row_value, "Y", 0]} if rows else {},
                                                                  "lists": [[[filed, witness, source]]], "documents": {}}
    calculation = {"component_periods": [["2022-01-01", "2022-12-31"], ["2023-01-01", "2023-09-30"], ["2022-01-01", "2022-09-30"]],
                   "component_origins": [["an"], ["yc"], ["yp"]], "component_values": ["100", "70", "95"]}
    rows_[-3]["reasons"] = ["valid_ttm_routes_disagree"]
    rows_[-3]["calculation_json"] = json.dumps({"period_end": "2023-09-30", "comparison": "conflict", "reported_route": {"value": None, "reasons": ["x"]},
                                                "quarter_sum_route": {"value": "60", "reasons": []},
                                                "accumulated_route": {"value": "75", "reasons": [], "origins": ["an", "yc", "yp"], "calculation": calculation}})
    return pl.DataFrame(rows_), c


def _decided(**k):
    out, _ = apply_contract(*_conflict(**k))
    r = last(out)
    return r, json.loads(r["calculation_json"])["accepted_quarters_candidate"], out


@pytest.mark.parametrize("mode", ["accepted_series_complete", "accepted_observation_quarters"])
def test_a_later_document_that_confirms_only_the_quarter_sum_gives_the_cell_the_sum_with_a_mark(mode):
    r, candidate, out = _decided(mode=mode)
    assert r["value"] == 60 and r["formula"] == "sum_four_accepted_observation_quarters"
    assert aq.NEXT_DOCUMENT_SUM in r["calculation_warnings"] and candidate["decision"] == aq.NEXT_DOCUMENT_DECISION and candidate["blockers"] == []
    record = candidate["route_conflict_next_document"]
    assert record["verdict"] == "quarter_sum" and record["leg"] == "prior" and record["accumulated_side"] == "95" and record["quarter_sum_side"] == "110"
    assert record["witness_document"] == "W" and record["accumulated_route_value"] == "75" and record["guard_version"] == "g"
    hypothesis = json.loads(r["hypotheses_json"])[-1]
    assert hypothesis["hypothesis"] == aq.NEXT_DOCUMENT_SUM and hypothesis["rule_version"] == "g" and hypothesis["witness_value"] == "110"
    assert last(out, "margin")["value"] == .6
    # the profit identity reads the sum as the route of the cell
    from marketdata.services import profit_identity
    assert profit_identity.current_route(r, "2023-09-30") == "S" and "S" in profit_identity.candidates(r, "2023-09-30")


@pytest.mark.parametrize("change,verdict", [
    ({"witness": "96"}, "accumulated"),  # the later document repeats the accumulated route
    ({"witness": "200"}, "neither"),
    ({"filed": "2024-01-15"}, "no_witness_at_cutoff"),  # filed after the cell's cutoff (2023-11-01)
    ({"source": "Y"}, "same_document_as_accumulated"),  # the document the accumulated route read the row from
    ({"source": "2022-12-31"}, "same_document_as_quarter_sum"),  # a document the sum read a quarter from
    ({"rows": False}, "no_disagreeing_witness"),
    ({"row_value": "95000"}, "row_not_comparable"),  # the guard's row is not the value the route read (scale)
])
def test_without_an_independent_confirmation_of_the_sum_the_accumulated_route_stands(change, verdict):
    r, candidate, _ = _decided(**change)
    assert r["value"] == 75 and r["formula"] == aq.CONFLICT_ROUTE and aq.NEXT_DOCUMENT_SUM not in r["calculation_warnings"]
    assert candidate["decision"] == "route_conflict_accumulated_route" and candidate["route_conflict_next_document"]["verdict"] == verdict


def test_a_witness_close_to_both_sides_keeps_the_accumulated_route():
    r, candidate, _ = _decided(witness="102", row_value="100")  # 100 by the accumulated route (row of 100) and 110 by the sum: 102 is close to 100 only
    assert candidate["route_conflict_next_document"]["verdict"] == "row_not_comparable"  # the route read 95, not 100
    assert aq.next_document_near(aq.Decimal("104"), aq.Decimal("100"), 0.05) and aq.next_document_near(aq.Decimal("104"), aq.Decimal("109"), 0.05)
    v = aq.next_document_verdict({"calculation": {"component_periods": [["2022-01-01", "2022-12-31"], ["2023-01-01", "2023-09-30"], ["2022-01-01", "2022-09-30"]],
                                                  "component_origins": [["an"], ["yc"], ["yp"]], "component_values": ["100", "70", "100"]}},
                                 [{"reference_date": d, "component_documents": [d]} for d in ("2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30")],
                                 [aq.Decimal(x) for x in ("-9", "0", "30", "40")], "2023-11-01",
                                 {"confirm_tolerance": 0.05, "rows": {"yp": ["100", "Y", 0]}, "lists": [[["2023-08-01", "104", "W"]]], "documents": {}})
    assert v["verdict"] == "both" and v["accumulated_side"] == "100" and v["quarter_sum_side"] == "109"


def test_the_last_version_filed_by_the_cutoff_is_the_witness():
    rows, c = _conflict()
    c["accepted_quarters"]["route_conflict_next_document"]["lists"] = [[["2023-08-01", "110", "W"], ["2023-10-01", "96", "W2"], ["2024-02-01", "110", "W3"]]]
    out, _ = apply_contract(rows, c)
    candidate = json.loads(last(out)["calculation_json"])["accepted_quarters_candidate"]
    assert last(out)["value"] == 75 and candidate["route_conflict_next_document"]["witness_document"] == "W2"


def test_without_the_key_the_conflict_rule_is_unchanged_and_a_malformed_key_is_refused():
    r, candidate, _ = _decided(rule=False)
    assert r["value"] == 75 and "route_conflict_next_document" not in candidate
    for bad in ({"rows": {"yp": ["95", "Y", 3]}}, {"lists": [[["2023-8-1", "110", "W"]]]}, {"confirm_tolerance": True}, {"rows": []}, {"documents": None}):
        rows, c = _conflict()
        c["accepted_quarters"]["route_conflict_next_document"].update(bad)
        with pytest.raises(ValueError, match="route_conflict_next_document"):
            apply_contract(rows, c)
    rows, c = _conflict()
    del c["accepted_quarters"]["route_conflict_accumulated"]
    with pytest.raises(ValueError, match="route_conflict_next_document"):
        apply_contract(rows, c)


def test_a_decomposition_that_is_not_one_row_per_leg_keeps_the_accumulated_route():
    rows, c = _conflict()
    calc = json.loads(rows["calculation_json"][len(rows) - 3])
    calc["accumulated_route"]["calculation"]["component_origins"][2] = ["yp", "yp2"]
    rows = rows.with_columns(pl.when(pl.int_range(pl.len()) == len(rows) - 3).then(pl.lit(json.dumps(calc))).otherwise(pl.col("calculation_json")).alias("calculation_json"))
    out, _ = apply_contract(rows, c)
    assert last(out)["value"] == 75
    assert json.loads(last(out)["calculation_json"])["accepted_quarters_candidate"]["route_conflict_next_document"]["verdict"] == "no_decomposition"


# --- the witnesses the preparation writes ----------------------------------------------------------------------------------------------------

Q1, Q2, Q3 = _key("2024-03-31", 1, 1), _key("2024-06-30", 1, 2), _key("2024-09-30", 1, 3)
N3 = _key("2025-09-30", 1, 9)  # the ITR of a year later, which repeats the nine months of 2024 as its comparative


def _rows(six=100_000_000.0, nine=160_000_000.0, alone=50_000_000.0, comparative=100_000_000.0, second=55_000_000.0):
    # the ITR of September says six months = nine months - third quarter alone = 110; the ITR of June filed 100, and the later document repeats 100
    return [_row(Q1, "2024-01-01", 45_000_000.0), _row(Q2, "2024-04-01", second), _row(Q2, "2024-01-01", six),
            _row(Q3, "2024-07-01", alone), _row(Q3, "2024-01-01", nine),
            _row(N3, "2024-01-01", comparative, order="PENÚLTIMO", end="2024-06-30")]


def _guard(rows, rule=RULE, filed=None):
    frame = pl.DataFrame(rows, schema_overrides={"equity_column": pl.String})
    docs = pl.DataFrame([_doc(k) | ({"filing_date": filed[k]} if k in (filed or {}) else {}) for k in sorted({r["document_key"] for r in rows})])
    windows = nd.witnesses(frame.filter(pl.col("exercise_order") == "ÚLTIMO"), docs, ACC_RULE)
    return windows, nd.guard(frame.select("canonical_id", "document_key", *nd.LINK, "analytic_value"), windows, rule, docs)


def test_every_row_of_a_window_its_witness_contradicts_is_listed_with_the_dated_witnesses():
    windows, g = _guard(_rows())
    assert windows.height == 2  # the six months (from the ITR of September) and the three months (from the ITR of June)
    rows = _rows()
    assert set(g["rows"]) == {rows[2]["canonical_id"], rows[5]["canonical_id"]}  # the six months, in its document and as the comparative of 2025
    assert g["rows"][rows[2]["canonical_id"]] == ["100000000", Q2, 0] and g["rows"][rows[5]["canonical_id"]] == ["100000000", N3, 0]
    assert g["lists"] == [[["2024-09-30", "110000000", Q3]]] and g["version"] == "desempate-teste" and g["views"] == ["reapresentado"]
    # every document of the companies listed, by the document it is a version of
    assert g["documents"][Q3] == "C|ITR|2024-09-30" and g["documents"][N3] == "C|ITR|2025-09-30"


def test_a_row_every_witness_confirms_is_left_out_and_every_dated_version_counts():
    assert _guard(_rows(six=110_000_000.0, comparative=108_000_000.0, second=65_000_000.0))[1]["rows"] == {}  # within 5%
    v2 = _key("2024-09-30", 2, 4)
    rows = _rows() + [_row(v2, "2024-07-01", 60_000_000.0), _row(v2, "2024-01-01", 160_000_000.0)]
    g = _guard(rows, filed={Q3: "2024-11-10", v2: "2025-02-01"})[1]
    assert g["lists"] == [[["2024-11-10", "110000000", Q3], ["2025-02-01", "100000000", v2]]]  # the restatement confirms 100: the row stays listed
    assert len(_guard(rows, filed={Q3: "2024-11-10", v2: None})[1]["lists"][0]) == 1  # a version without a filing date is not a witness


def test_the_rule_file_is_registered_and_a_malformed_one_is_refused(tmp_path):
    from marketdata.live import update, versao

    rule = nd.settings(Path(__file__).resolve().parents[1])
    assert rule["views"] == ["reapresentado"] and rule["confirm_tolerance"] == 0.05 and rule["version"] == "conflito_rotas_desempate_20261213"
    assert update.NEXT_DOCUMENT == nd.RULE and update.NEXT_DOCUMENT in update.CONTRACT_RULES and nd.RULE.as_posix() in versao.RULE_FILES
    assert nd.settings(tmp_path) is None
    for bad in ({"version": ""}, {"views": ["pit"]}, {"views": []}, {"confirm_tolerance": 0.5}, {"confirm_tolerance": True}, {"extra": 1},
                {"only_original_annual": 1}):
        with pytest.raises(ValueError):
            nd.validate(RULE | bad)


def test_the_preparation_writes_the_witnesses_only_in_the_restated_contracts(tmp_path):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    rows = _rows()
    docs = pl.DataFrame([_doc(k) for k in sorted({r["document_key"] for r in rows})])
    docs.write_parquet(tmp_path / update.DOCUMENTS)
    docs.write_parquet(tmp_path / update.DOCUMENTS_RESTATED)
    for suffix in update.VARIANTS.values():
        for stage in update.STAGES:
            pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(run.base / f"{stage}_candidate_accounts_v17{suffix}.parquet")
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    (tmp_path / update.NEXT_DOCUMENT).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.NEXT_DOCUMENT).write_text(json.dumps(RULE), encoding="utf8")
    with pytest.raises(ValueError, match="pede"):  # without the rule of the ITR rows and of the conflict it decides
        update._revenue_breaks(run, {}, [], inputs)
    (tmp_path / update.ACCUMULATED).write_text(json.dumps(ACC_RULE), encoding="utf8")
    (tmp_path / update.ROUTE_CONFLICT).write_text(json.dumps({"version": "conflito_teste"}), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["desempate_documento_seguinte"] == {"janelas_com_testemunha": 2, "linhas_das_janelas": 3, "linhas_com_testemunha_que_discorda": 2,
                                                       "listas": 1, "documentos": 4, "visoes": ["reapresentado"], "anuais_originais": None}
    for name in update.CONTRACTS:
        assert "route_conflict_next_document" not in json.loads((inputs / name).read_text("utf8"))["accepted_quarters"]  # the PIT does not change
        restated = json.loads((inputs / update._restated_name(name)).read_text("utf8"))["accepted_quarters"]["route_conflict_next_document"]
        assert set(restated["rows"]) == {rows[2]["canonical_id"], rows[5]["canonical_id"]}
        assert receipt["contratos"][name]["conflito_rotas_desempate"] is None
        assert receipt["contratos"][update._restated_name(name)]["conflito_rotas_desempate"] == "desempate-teste"


# --- the review of PR 91 (13/12/2026) -------------------------------------------------------------------------------------------------------

CALC = {"component_periods": [["2022-01-01", "2022-12-31"], ["2023-01-01", "2023-09-30"], ["2022-01-01", "2022-09-30"]],
        "component_origins": [["an"], ["yc"], ["yp"]], "component_values": ["100", "70", "95"]}
PARTS = [{"reference_date": d, "component_documents": [f"C|ITR|{d}|1|{i}"]} for i, d in enumerate(("2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30"))]
VALUES = [aq.Decimal(x) for x in ("-10", "0", "30", "40")]
DOCS = {f"C|ITR|{d}|{v}|{n}": f"C|ITR|{d}" for d in ("2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30") for v, n in ((1, 0), (1, 1), (1, 2), (1, 3), (2, 99))}


def _verdict(calc=CALC, rows=None, lists=None, documents=DOCS):
    return aq.next_document_verdict({"calculation": calc}, PARTS, VALUES, "2023-11-01", {"confirm_tolerance": 0.05, "rows": rows or {"yp": ["95", "Y", 0]},
                                                                                         "lists": lists or [[["2023-08-01", "110", "W"]]], "documents": documents})


def test_a1_the_single_income_statement_route_keeps_the_cell_on_the_sum_and_takes_its_followers_there():
    from marketdata.services import dre_route as dr
    from marketdata.services import profit_identity as pi
    r, candidate, _ = _decided()
    end = "2023-09-30"
    assert "A" not in pi.candidates(r, end) and pi.by_next_document(r)  # the route the later document contradicted is not a candidate

    def sibling(variable, value):
        selection = {"period_start": "2022-10-01", "period_end": end, "selected_route": pi.ROUTE_NAMES["A"],
                     "reported_route": {"value": None, "reasons": ["x"], "origins": []},
                     "accumulated_route": {"value": str(value), "reasons": [], "origins": ["oa"]},
                     "quarter_sum_route": {"value": None, "reasons": ["x"], "origins": []}}
        return {"variable": variable, "value": value, "value_decimal": str(value), "reasons": [], "status": "available", "formula": pi.ROUTE_NAMES["A"],
                "calculation_json": json.dumps({"method": "accepted_quarters_route_selection", "original_route": {"method": "m", "inputs": [selection]}}),
                "component_documents": ["doc_A"], "evidence_class": "class_A", "calculation_warnings": []}

    group = {"revenue_ttm": dict(r, variable="revenue_ttm"), "ebit_ttm": sibling("ebit_ttm", 20), "profit_before_tax_ttm": sibling("profit_before_tax_ttm", 15),
             "income_tax_ttm": sibling("income_tax_ttm", -5), "net_income_total_ttm": sibling("net_income_total_ttm", 10),
             "discontinued_profit_ttm": sibling("discontinued_profit_ttm", 0), "net_income_owners_ttm": sibling("net_income_owners_ttm", 9)}
    dr.apply("C", end, group, {"version": "t", "followers": {"net_income_owners_ttm": "net_income_total_ttm"}}, "v")
    cell = group["revenue_ttm"]
    assert cell["value"] == 60 and cell["formula"] == pi.ROUTE_NAMES["S"] and dr.EXCEPTION_SUM in cell["calculation_warnings"]
    assert group["ebit_ttm"]["value"] == 20  # the siblings are not restricted by it


def test_a2_the_sum_needs_the_other_leg_within_the_tolerance_or_confirmed():
    # the current leg also disagrees (accumulated 60, sum 70): the witness of the prior leg alone does not give the cell the sum
    calc = dict(CALC, component_values=["100", "60", "95"])
    v = _verdict(calc)
    assert v["verdict"] == "other_leg_unconfirmed" and v["other_leg"] == "current" and v["other_leg_verdict"] == "no_disagreeing_witness"
    v = _verdict(calc, rows={"yp": ["95", "Y", 0], "yc": ["60", "Y2", 1]}, lists=[[["2023-08-01", "110", "W"]], [["2023-11-01", "70", "W2"]]])
    assert v["verdict"] == "quarter_sum" and v["other_leg_verdict"] == "quarter_sum"
    assert _verdict(dict(CALC, component_values=["100", "68", "95"]))["verdict"] == "quarter_sum"  # 68 x 70: within 5%


def test_a3_another_version_of_a_document_of_the_sum_is_not_independent():
    assert _verdict(lists=[[["2023-08-01", "110", "C|ITR|2022-12-31|2|99"]]])["verdict"] == "same_document_as_quarter_sum"
    assert _verdict(rows={"yp": ["95", "C|ITR|2023-09-30|1|3", 0]}, lists=[[["2023-08-01", "110", "C|ITR|2023-09-30|2|99"]]])["verdict"] == \
        "same_document_as_accumulated"
    assert _verdict(lists=[[["2023-08-01", "110", "C|ITR|2022-12-31|2|99"]]], documents={})["verdict"] == "quarter_sum"  # without the map, by key


@pytest.mark.parametrize("mode", ["accepted_observation_quarters", "accepted_series_complete"])
def test_m1_another_hard_cause_of_the_cell_keeps_the_accumulated_route(mode):
    rows, c = _conflict(mode=mode)
    i = len(rows) - 3
    rows = rows.with_columns(pl.when(pl.int_range(pl.len()) == i).then(pl.lit(["valid_ttm_routes_disagree", "outra_causa_dura"]))
                             .otherwise(pl.col("reasons")).alias("reasons"))
    out, _ = apply_contract(rows, c)
    record = json.loads(last(out)["calculation_json"])["accepted_quarters_candidate"]["route_conflict_next_document"]
    assert last(out)["value"] == 75 and record["verdict"] == "quarter_sum" and record["other_hard_cause"] and not record["took_quarter_sum"]


def test_m4_the_record_says_whether_the_sum_took_the_cell():
    assert _decided()[1]["route_conflict_next_document"]["took_quarter_sum"] is True
    assert _decided(witness="96")[1]["route_conflict_next_document"]["took_quarter_sum"] is False


def test_q1_with_only_original_annual_the_sum_wins_only_over_an_original_annual():
    guard = {"confirm_tolerance": 0.05, "rows": {"yp": ["95", "Y", 0]}, "lists": [[["2023-08-01", "110", "W"]]], "documents": {}, "original_annual": ["an"]}
    assert aq.next_document_verdict({"calculation": CALC}, PARTS, VALUES, "2023-11-01", guard)["verdict"] == "quarter_sum"
    guard["original_annual"] = ["outro"]
    assert aq.next_document_verdict({"calculation": CALC}, PARTS, VALUES, "2023-11-01", guard)["verdict"] == "annual_restated"
    rows, c = _conflict()
    c["accepted_quarters"]["route_conflict_next_document"]["original_annual"] = ["outro"]
    out, _ = apply_contract(rows, c)
    assert last(out)["value"] == 75


def test_q1_the_preparation_lists_the_annual_rows_of_the_original_annual_document(tmp_path):
    annual, later = _key("2024-12-31", 1, 7, "DFP"), _key("2025-12-31", 1, 8, "DFP")
    rows = _rows() + [_row(annual, "2024-01-01", 300_000_000.0), _row(later, "2024-01-01", 310_000_000.0, order="PENÚLTIMO", end="2024-12-31")]
    frame = pl.DataFrame(rows, schema_overrides={"equity_column": pl.String})
    frame.write_parquet(tmp_path / "t.parquet")
    docs = pl.DataFrame([_doc(k) for k in sorted({r["document_key"] for r in rows})])
    windows, g = _guard(rows)
    listed = nd.original_annuals([tmp_path / "t.parquet"], frame.select("canonical_id", "document_key", *nd.LINK, "analytic_value"), g["rows"], docs, ["DRE"])
    assert listed == [rows[-2]["canonical_id"]]  # the annual of the 2024 DFP, not its comparative in the 2025 DFP
    assert nd.validate(RULE | {"only_original_annual": True}) and nd.settings(Path(__file__).resolve().parents[1])["only_original_annual"] is True
    with pytest.raises(ValueError):
        nd.validate(RULE | {"only_original_annual": "sim"})
