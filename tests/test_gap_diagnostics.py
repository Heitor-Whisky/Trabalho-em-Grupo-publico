import json

import polars as pl
import pytest

from marketdata.services import gap_diagnostics as gd


def q4_missing_nine_months():
    """Q4 = FY - 9M with the 9M operand absent at the DFP cutoff (engine shape)."""
    return {"method": "mapped:revenue", "weights": [1], "operand_status": [{"selected": True, "reasons": ["account_period_not_available_at_cutoff", "missing_or_restricted_component"], "origins": [], "value": None}],
            "inputs": [{"method": "annual_minus_nine_months", "weights": [1, -1], "window_start": "2016-10-01", "window_end": "2016-12-31",
                        "inputs": [{"method": "reported"}, {}],
                        "operand_status": [{"selected": True, "reasons": [], "origins": ["fy"], "value": "10"},
                                           {"selected": True, "reasons": ["account_period_not_available_at_cutoff"], "origins": [], "value": None}]}]}


def documents(late_version=2):
    rows = [("A|ITR|2016-09-30", "A", "2016-09-30", "ITR", late_version, "2017-04-29"),
            ("A|DFP|2016-12-31", "A", "2016-12-31", "DFP", 1, "2017-04-11")]
    index = {}
    for key, company, ref, kind, version, filed in rows:
        index.setdefault((company, ref), []).append({"document_key": key, "company_id": company, "reference_date": ref,
                                                     "document_type": kind, "filing_version": version, "filing_date": filed})
    return index


def test_absent_nine_months_operand_is_located_with_exact_window():
    assert gd.absent_operands(q4_missing_nine_months(), "2016-12-31") == [("YTD9M_ITR", ("2016-01-01", "2016-09-30"))]


@pytest.mark.parametrize("version,cause", [(2, "source_refiled_after_cutoff"), (1, "source_first_filed_after_cutoff")])
def test_late_document_is_split_by_surviving_version(version, cause):
    got, doc = gd.locate(documents(version), "A", ("2016-01-01", "2016-09-30"), "2017-04-11")
    assert got == cause and doc["filing_date"] == "2017-04-29"


def test_known_document_without_window_and_missing_document():
    assert gd.locate(documents(), "A", ("2016-10-01", "2016-12-31"), "2017-04-11")[0] == "source_window_never_published"
    assert gd.locate(documents(), "A", ("2015-01-01", "2015-09-30"), "2017-04-11")[0] == "source_document_absent"


def test_classify_q4_gap_and_restatement_refinement():
    cell = {"company_id": "A", "reference_date": "2016-12-31", "knowledge_date": "2017-04-11", "variable": "revenue_quarter",
            "reasons": ["account_period_not_available_at_cutoff", "missing_or_restricted_component"]}
    causes, operand, operands = gd.classify(cell, json.dumps(q4_missing_nine_months()), documents())
    assert causes == ["source_refiled_after_cutoff"] and operand == "YTD9M_ITR"
    assert operands[0]["document_key"] == "A|ITR|2016-09-30"
    restated = cell | {"reasons": ["accounting_basis_unproven_after_restatement"]}
    causes, _, _ = gd.classify(restated, json.dumps({"accounting_basis": {"continuity_not_applied": "operand_period_restated"}}), documents())
    assert causes == ["basis_operand_restated"]


def test_unknown_reason_is_unmapped_never_silently_dropped():
    cell = {"company_id": "A", "reference_date": "2016-06-30", "knowledge_date": "2016-08-01", "variable": "ebit_quarter",
            "reasons": ["some_new_engine_reason"]}
    assert gd.classify(cell, "{}", documents())[0] == ["unmapped"]


def test_vocabulary_is_closed():
    assert set(gd.REASON_CAUSE.values()) | set(gd.REASON_PREFIX_CAUSE.values()) | set(gd.CONTINUITY_CAUSE.values()) <= set(gd.CAUSES)
    assert gd.CAUSES[-1] == "unmapped"


def write_partition(tmp_path):
    parts = tmp_path / "partitions"
    parts.mkdir()
    rows = []
    # Q4 2016 revenue missing between valid neighbours; 2017-03-31 observation row absent.
    for ref, known, value, calc, reasons in [
            ("2016-06-30", "2016-08-01", 1.0, "{}", []), ("2016-09-30", "2017-04-29", 2.0, "{}", []),
            ("2016-12-31", "2017-04-11", None, json.dumps(q4_missing_nine_months()), ["account_period_not_available_at_cutoff", "missing_or_restricted_component"]),
            ("2017-06-30", "2017-08-01", 3.0, "{}", [])]:
        rows.append({"company_id": "A", "reference_date": ref, "knowledge_date": known, "variable": "revenue_quarter", "value": value,
                     "reasons": reasons, "calculation_route": "reported", "evidence_class": "reported" if value else "unavailable",
                     "hypotheses_json": "[]", "requested_consolidated": True, "calculation_json": calc})
    pl.DataFrame(rows).write_parquet(parts / "A.parquet")
    docs = tmp_path / "documents.parquet"
    pl.DataFrame([d for v in documents().values() for d in v]).with_columns(pl.lit(True).alias("has_original")).write_parquet(docs)
    return parts, docs


def test_diagnose_end_to_end_states_causes_and_flags(tmp_path):
    parts, docs = write_partition(tmp_path)
    cells, operands = gd.diagnose(parts, docs, ["revenue_quarter"])
    by_date = {r["reference_date"]: r for r in cells.to_dicts()}
    assert by_date["2016-12-31"]["gap_state"] == "internal"
    assert by_date["2016-12-31"]["primary_cause"] == "source_refiled_after_cutoff"
    assert by_date["2017-03-31"]["row_absent"] and by_date["2017-03-31"]["gap_state"] == "internal"
    assert by_date["2017-03-31"]["primary_cause"] == "source_document_absent"
    assert by_date["2016-06-30"]["route_class"] == "reported"
    assert operands.height == 1 and operands["role"][0] == "YTD9M_ITR"
    flags = gd.panel_flags(cells)
    assert {"revenue_quarter__gap", "revenue_quarter__gap_cause", "revenue_quarter__route_class"} <= set(flags.columns)
    assert flags.filter(pl.col("reference_date") == "2016-12-31")["core_internal_gap_count"][0] == 1


def test_gate_requires_reclassification_for_new_sandwich(tmp_path):
    key = {"company_id": "A", "variable": "cfo_ttm"}
    before = pl.DataFrame([key | {"reference_date": "2016-12-31", "gap_state": "trailing", "primary_cause": "source_document_absent"},
                           key | {"reference_date": "2017-03-31", "gap_state": "trailing", "primary_cause": "source_document_absent"}])
    after = pl.DataFrame([key | {"reference_date": "2016-12-31", "gap_state": "internal", "primary_cause": "source_document_absent"},
                          key | {"reference_date": "2017-03-31", "gap_state": "available", "primary_cause": None}])
    failures = gd.gate(before, after)
    assert "became_internal_without_reclassification" in failures["failure"].to_list()
    listed = pl.DataFrame([key | {"reference_date": "2016-12-31", "justification": "partial recovery"}])
    assert gd.gate(before, after, listed).height == 0


def test_gate_flags_lost_values_and_unmapped_internal():
    key = {"company_id": "A", "variable": "ebit_quarter"}
    before = pl.DataFrame([key | {"reference_date": "2016-12-31", "gap_state": "available", "primary_cause": None}])
    after = pl.DataFrame([key | {"reference_date": "2016-12-31", "gap_state": "internal", "primary_cause": "unmapped"}])
    failures = set(gd.gate(before, after)["failure"].to_list())
    assert {"available_value_lost", "internal_gap_unmapped", "internal_count_increased_for_cause"} <= failures


def test_cross_row_growth_inherits_component_cause():
    cell = {"company_id": "A", "reference_date": "2017-03-31", "knowledge_date": "2017-05-01", "variable": "revenue_ttm_yoy_panel",
            "reasons": ["cross_row_denominator_missing", "missing_or_restricted_component"]}
    causes, _, _ = gd.classify(cell, "{}", documents())
    assert causes == ["component_pending"]
    records = [{"reference_date": "2017-03-31", "variable": "revenue_ttm_yoy_panel", "primary_cause": "component_pending",
                "causes": causes, "reasons": cell["reasons"], "primary_operand": None},
               {"reference_date": "2016-03-31", "variable": "revenue_ttm", "primary_cause": "source_refiled_after_cutoff",
                "causes": ["source_refiled_after_cutoff"], "reasons": [], "primary_operand": "FY_DFP"}]
    gd._inherit_component_causes(records)
    assert records[0]["primary_cause"] == "source_refiled_after_cutoff"
    assert records[0]["primary_operand"] == "component_revenue_ttm"


def test_known_document_without_the_cell_scope_is_a_scope_transition():
    docs = documents()
    for d in docs[("A", "2016-09-30")]:
        d.update(filing_date="2016-11-01", regimes=[False])
    assert gd.locate(docs, "A", ("2016-01-01", "2016-09-30"), "2017-04-11", True)[0] == "scope_transition_blocked"
    assert gd.locate(docs, "A", ("2016-01-01", "2016-09-30"), "2017-04-11", False)[0] == "source_window_never_published"


def test_rejected_january_route_and_ambiguous_definitions_are_mapped():
    fallback = {"method": "fiscal_ytd_difference_noncalendar", "inputs": [], "operand_status": [],
                "rejected_january_route_json": json.dumps(q4_missing_nine_months())}
    assert gd.absent_operands(fallback, "2016-12-31") == [("YTD9M_ITR", ("2016-01-01", "2016-09-30"))]
    assert gd._reason_cause("ambiguous_total_components_or_definitions:revenue") == "account_label_not_verified"


def test_absent_quarter_filed_by_the_predecessor_issuer(tmp_path):
    """A quarter missing under the successor's code but filed by its declared predecessor (IMC 023574 <- 022438 in v14.1)."""
    parts, docs = write_partition(tmp_path)
    frame = pl.read_parquet(docs)
    predecessor = frame.head(1).with_columns(pl.lit("P|ITR|2017-03-31").alias("document_key"), pl.lit("P").alias("company_id"),
                                             pl.lit("2017-03-31").alias("reference_date"))
    pl.concat([frame, predecessor]).write_parquet(docs)
    plain = {r["reference_date"]: r for r in gd.diagnose(parts, docs, ["revenue_quarter"])[0].to_dicts()}
    assert plain["2017-03-31"]["primary_cause"] == "source_document_absent"
    linked = {r["reference_date"]: r for r in gd.diagnose(parts, docs, ["revenue_quarter"], [{"company_id": "A", "predecessor": "P"}])[0].to_dicts()}
    assert linked["2017-03-31"]["primary_cause"] == "source_filed_under_predecessor"


def test_scope_transition_precedes_basis_context():
    """When both apply, the blocked scope transition is the cause; the basis evidence was computed from empty origins."""
    assert gd.RANK["scope_transition_blocked"] < gd.RANK["basis_context_unwaived"]
    assert gd.RANK["source_filed_under_predecessor"] < gd.RANK["source_document_absent"]
