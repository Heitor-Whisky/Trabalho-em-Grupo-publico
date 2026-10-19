"""Deferred-cutoff recovery: CEMIG-like refiled ITR 9M received after the DFP."""
from decimal import Decimal
from types import SimpleNamespace

from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.analytics.deferred_knowledge import HYPOTHESIS, candidate_cutoffs, record_fields, recover, replaced_windows
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from tests.test_knowledge_quarters import M, docs, row

POLICY = ComparabilityPolicy({"schema_version": 1, "id": "B", "version": "test", "mode": "continuity_hypothesis",
                              "conflict_search": "local_structured_and_scoped_catalog",
                              "notes_review": "only_explicit_catalog_scopes"})
ON = {"enabled": True}


def rows_2023(extra=()):
    return [row("2023-03-31", "2023-01-01", 10, "2023-05-01"),
            row("2023-06-30", "2023-01-01", 30, "2023-08-01"),
            # Surviving version 2 of the Q3 ITR, received after the DFP.
            row("2023-09-30", "2023-01-01", 60, "2024-04-29", version=2),
            row("2023-12-31", "2023-01-01", 100, "2024-04-11"), *extra]


def run(rows, config=ON):
    documents = docs(rows)
    obs = next(d for d in documents if d["reference_date"] == "2023-12-31")
    factory = lambda r, d, o: KnowledgeQuarters(r, d, o, comparability_policy=POLICY)
    compute = lambda e: {"q4": e.quarter(M, "2023-12-31"), "q2": e.quarter(M, "2023-06-30"), "ttm": e.ttm(M, "2023-12-31")}
    engine = factory(rows, documents, obs)
    cells = compute(engine)
    return cells, *recover(factory, compute, rows, documents, obs, engine, cells, config)


def test_refiled_nine_months_recovers_q4_at_its_receipt_date():
    cells, recovered, audit = run(rows_2023())
    assert cells["q4"].value is None and cells["q4"].reasons <= {"account_period_not_available_at_cutoff", "missing_or_restricted_component"}
    cell, _, cutoff = recovered["q4"]
    assert cell.value == Decimal(40) and cutoff == "2024-04-29" and not cell.reasons
    assumption = cell.calculation["continuity_assumption"]
    assert assumption["hypothesis"] == HYPOTHESIS and assumption["cutoff_original"] == "2024-04-11"
    assert set(recovered) == {"q4"} and audit["rejected"] is None


def test_disabled_is_a_no_op():
    assert run(rows_2023(), {"enabled": False})[1] == {}


def test_restricted_operand_is_retried_but_not_accepted_while_restricted():
    restricted = [row("2023-09-30", "2023-01-01", None, "2024-03-01", quality_status="value_conflict"),
                  row("2023-03-31", "2023-01-01", 10, "2023-05-01"), row("2023-06-30", "2023-01-01", 30, "2023-08-01"),
                  row("2023-12-31", "2023-01-01", 100, "2024-04-11")]
    cells, recovered, _ = run(restricted)
    assert cells["q4"].value is None and "value_conflict" in cells["q4"].reasons and recovered == {}


def test_late_comparative_changing_another_value_does_not_replace_it():
    # The late Q3 filing also restates 6M (30 -> 31). Q2 keeps its value known
    # at the cutoff; Q4 uses only a window that did not exist before.
    extra = [row("2023-06-30", "2023-01-01", 31, "2024-04-29", version=2, ref="2023-09-30")]
    cells, recovered, audit = run(rows_2023(extra))
    assert cells["q2"].value == Decimal(20) and "q2" not in recovered
    assert recovered["q4"][0].value == Decimal(40)
    assert "q2" in audit["values_changed_at_deferred_cutoff_not_applied"]["2024-04-29"]


def test_late_operand_replacing_a_known_window_is_rejected():
    known = {"canonical_id": "old", "analytic_value": Decimal(30)}
    late = {"canonical_id": "new", "analytic_value": Decimal(31), "filing_date": "2024-04-29",
            "statement_type": "DRE", "account_code": "x", "start_date": "2023-01-01", "end_date": "2023-06-30"}
    engine = SimpleNamespace(cutoff="2024-04-11", tolerance=Decimal("0.01"),
                             index={("DRE", "x", "2023-01-01", "2023-06-30"): [known]})
    later = SimpleNamespace(history_by_origin={"new": late})
    cell = SimpleNamespace(origins={"new"})
    assert replaced_windows(cell, later, engine)[0]["replaced_origin"] == "old"
    assert replaced_windows(cell, later, SimpleNamespace(cutoff="2024-04-11", tolerance=Decimal("0.01"), index={})) == []


def test_later_period_comparatives_are_not_admitted():
    rows = [row("2023-03-31", "2023-01-01", 10, "2023-05-01"), row("2023-06-30", "2023-01-01", 30, "2023-08-01"),
            row("2023-12-31", "2023-01-01", 100, "2024-04-11"),
            # Only a next-year ITR carries the 9M 2023 window: that is as-restated, not deferral.
            row("2023-09-30", "2023-01-01", 60, "2024-05-10", ref="2024-03-31")]
    documents = docs(rows)
    obs = next(d for d in documents if d["reference_date"] == "2023-12-31")
    assert candidate_cutoffs(documents, obs, 9) == []
    assert run(rows)[1] == {}


def test_record_fields_mark_availability():
    recovered = {"q4": (None, None, "2024-04-29")}
    assert record_fields(recovered, "q4", True) == {"deferred_cutoff": "2024-04-29", "result_available_from": "2024-04-29",
                                                    "result_known_at_observation_cutoff": False}
    assert record_fields(recovered, "q2", True) == {"deferred_cutoff": None}
    assert record_fields(recovered, "q4", False) == {}


def _same_reference_case():
    """Sinqia-like (v14.1): an ITR of 31/12 without the cash-flow total (received 17/03) and the DFP of the same
    reference with the annual total (18/03); a sibling account keeps the ITR alive at the cutoff."""
    from marketdata.analytics.advanced_indicators import unavailable
    itr = [dict(r, document_type="ITR") for r in [row("2023-12-31", "2023-01-01", 7, "2024-03-17", account_code="y")]]
    dfp = [dict(r, document_key="dfp", document_id="dfp", canonical_id="dfp|x") for r in [row("2023-12-31", "2023-01-01", 100, "2024-03-18")]]
    rows = itr + dfp
    documents = docs(rows)
    obs = next(d for d in documents if d["document_type"] == "ITR")
    factory = lambda r, d, o: KnowledgeQuarters(r, d, o, comparability_policy=POLICY)

    def compute(e):
        cell = e.ttm(M, "2023-12-31")
        return {"cfo": cell if cell.origins else unavailable("mapping_or_source_unavailable:cfo")}
    engine = factory(rows, documents, obs)
    return factory, compute, rows, documents, obs, engine


def test_same_reference_document_supplies_an_absent_account_at_its_receipt_date():
    factory, compute, rows, documents, obs, engine = _same_reference_case()
    cells = compute(engine)
    assert cells["cfo"].value is None and "mapping_or_source_unavailable:cfo" in cells["cfo"].reasons
    assert recover(factory, compute, rows, documents, obs, engine, cells, ON)[0] == {}  # off by default
    recovered, _ = recover(factory, compute, rows, documents, obs, engine, cells, {"enabled": True, "same_reference_documents": True})
    cell, _, cutoff = recovered["cfo"]
    assert cell.value == Decimal(100) and cutoff == "2024-03-18"
    assert cell.calculation["continuity_assumption"]["same_reference_documents"] == ["dfp"]
    assert record_fields(recovered, "cfo", True)["result_available_from"] == "2024-03-18"
    assert candidate_cutoffs(documents, obs, 9) == [] and candidate_cutoffs(documents, obs, 9, True) == ["2024-03-18"]


def test_same_reference_pass_rejects_a_cell_completed_only_by_an_earlier_reference_refiling():
    """v14.1: a cell absent from the pinned document and completed at a same-reference cutoff only by rows of an earlier
    reference is not accepted (the rule is the later document of the same reference)."""
    from marketdata.analytics.advanced_indicators import unavailable
    itr = [dict(r, document_type="ITR") for r in [row("2023-12-31", "2023-01-01", 7, "2024-03-17", account_code="y")]]
    # the "later document of the same reference" carries only another account; the 9M of the account comes from a Q3 refiling
    dfp = [dict(r, document_key="dfp", document_id="dfp", canonical_id="dfp|z") for r in [row("2023-12-31", "2023-01-01", 5, "2024-03-18", account_code="z")]]
    q3 = [row("2023-09-30", "2023-01-01", 60, "2024-03-18", version=2)]
    rows = itr + dfp + q3
    documents = docs(rows)
    obs = next(d for d in documents if d["document_type"] == "ITR" and d["reference_date"] == "2023-12-31")
    factory = lambda r, d, o: KnowledgeQuarters(r, d, o, comparability_policy=POLICY)

    def compute(e):
        cell = e.reported(M, "2023-01-01", "2023-09-30")
        return {"nine_months": cell if cell.origins else unavailable("mapping_or_source_unavailable:x")}
    engine = factory(rows, documents, obs)
    cells = compute(engine)
    recovered, audit = recover(factory, compute, rows, documents, obs, engine, cells, {"enabled": True, "same_reference_documents": True})
    assert "nine_months" not in recovered
    assert audit["rejected_cells"]["nine_months"]["reason"] == "same_reference_cutoff_without_same_reference_operand"
