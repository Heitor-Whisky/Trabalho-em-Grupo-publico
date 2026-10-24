"""v12 engine tasks of the E07 theme: fiscal March TTM at calendar quarter ends and the relative tolerance for immaterial routes."""
from decimal import Decimal

import pytest

from marketdata.analytics.comparability_policy import ComparabilityPolicy, result_metadata
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from tests.test_knowledge_quarters import M, docs, engine, row
from tests.test_noncalendar_fiscal import B


def march_rows():
    """Fiscal year April-March (Cosan-like): the DFP of 03/2011 and the ITR of 06/2011 with its fiscal comparative."""
    return [row("2011-03-31", "2010-04-01", 400, "2011-06-01", document_type="DFP"),
            row("2011-06-30", "2011-04-01", 120, "2011-08-10"),
            row("2010-06-30", "2010-04-01", 100, "2011-08-10", ref="2011-06-30")]


def march_engine(**extra):
    r = march_rows()
    d = docs(r)
    for x in d:
        if x["reference_date"] == "2011-03-31":
            x["document_type"] = "DFP"
    obs = next(x for x in d if x["reference_date"] == "2011-06-30")
    return KnowledgeQuarters(r, d, obs, comparability_policy=ComparabilityPolicy(B | {"fiscal_calendar": "document_derived", **extra}))


def test_fiscal_march_ttm_route_is_opt_in():
    assert march_engine().ttm_accumulated(M, "2011-06-30").value is None
    cell = march_engine(fiscal_quarter_end_years=True).ttm_accumulated(M, "2011-06-30")
    assert cell.value == Decimal(420)  # FY(Apr10-Mar11) + Q1(Apr-Jun11) - Q1(Apr-Jun10)
    assert cell.calculation["component_periods"] == [["2010-04-01", "2011-03-31"], ["2011-04-01", "2011-06-30"], ["2010-04-01", "2010-06-30"]]
    assert cell.calculation["fiscal_calendar"]["mode"] == "document_derived_quarter_end_year"


def test_fiscal_quarter_end_years_requires_the_fiscal_calendar():
    with pytest.raises(ValueError):
        ComparabilityPolicy(B | {"fiscal_quarter_end_years": True})


def relative_engine(fraction=None):
    from tests.test_ttm_reported_routes import intermediate_rows
    r = intermediate_rows()
    d = docs(r)
    extra = {"route_relative_tolerance": {"version": "teste", "fraction": fraction, "max_source_units": 10}} if fraction else {}
    e = KnowledgeQuarters(r, d, d[-1], comparability_policy=ComparabilityPolicy(B | extra))
    old = e.ttm(M, "2023-09-30")
    e.ttm_accumulated = lambda mapping, end: Cell(Decimal(101), origins=old.origins, signatures=old.signatures, formula="independent_valid_route")
    return e


def test_relative_tolerance_accepts_only_within_the_fraction_and_labels_it():
    assert "valid_ttm_routes_disagree" in relative_engine().ttm(M, "2023-09-30").reasons
    assert "valid_ttm_routes_disagree" in relative_engine("0.005").ttm(M, "2023-09-30").reasons  # 1 > 0.5% of 101
    e = relative_engine("0.01")
    cell = e.ttm(M, "2023-09-30")
    assert cell.value == Decimal(100) and not cell.reasons
    assumption = cell.calculation["tolerance_assumption"]
    assert assumption["hypothesis"] == "immaterial_route_difference_accepted" and Decimal(assumption["relative_bound"]) == Decimal("1.01")
    metadata = result_metadata(cell, e)
    assert "route_difference_accepted_relative_immaterial" in metadata["calculation_warnings"] and metadata["hypothesis_dependent"]


def test_relative_tolerance_on_a_quarter_direct_versus_difference():
    rows = [row("2023-03-31", "2023-01-01", 1000, "2023-05-01"), row("2023-06-30", "2023-01-01", 2005, "2023-08-01"),
            row("2023-06-30", "2023-04-01", 1000, "2023-08-01"),
            row("2023-03-31", "2023-01-01", 1000, "2023-08-01", ref="2023-06-30")]  # bridge: the 1T inside the 2T document
    d = docs(rows)
    strict = KnowledgeQuarters(rows, d, d[-1], comparability_policy=ComparabilityPolicy(B))
    assert strict.quarter(M, "2023-06-30").value is None
    loose = KnowledgeQuarters(rows, d, d[-1], comparability_policy=ComparabilityPolicy(
        B | {"route_relative_tolerance": {"version": "teste", "fraction": "0.01", "max_source_units": 10}}))
    cell = loose.quarter(M, "2023-06-30")
    assert cell.value == Decimal(1000) and cell.formula == "reported_accepted_relative_immaterial"
    assert cell.calculation["tolerance_assumption"]["difference"] == "-5"
    # the cap in source units binds: in UNIDADE scale with a 2-unit cap, the same difference of 5 is rejected
    unit_rows = [dict(r, scale="UNIDADE") for r in rows]
    capped = KnowledgeQuarters(unit_rows, docs(unit_rows), docs(unit_rows)[-1], comparability_policy=ComparabilityPolicy(
        B | {"route_relative_tolerance": {"version": "teste", "fraction": "0.01", "max_source_units": 2}}))
    assert capped.quarter(M, "2023-06-30").value is None


@pytest.mark.parametrize("bad", [{"fraction": "0.02", "version": "v", "max_source_units": 10}, {"fraction": "0.01", "max_source_units": 10},
                                 {"fraction": "0", "version": "v", "max_source_units": 10}, {"fraction": "0.01", "version": "v", "max_source_units": 0},
                                 {"fraction": "0.01", "version": "v", "max_source_units": 11}, "0.01"])
def test_relative_tolerance_validation(bad):
    with pytest.raises(ValueError):
        ComparabilityPolicy(B | {"route_relative_tolerance": bad})


def test_relative_tolerance_without_unit_cap():
    """The v12 setting: only the fraction of the larger compared value (0.1%)."""
    policy = {"route_relative_tolerance": {"version": "v", "fraction": "0.001"}}
    ComparabilityPolicy(B | policy)
    from tests.test_ttm_reported_routes import intermediate_rows
    r = intermediate_rows()
    d = docs(r)
    big = KnowledgeQuarters(r, d, d[-1], comparability_policy=ComparabilityPolicy(B | {"route_relative_tolerance": {"version": "v", "fraction": "0.01"}}))
    old = big.ttm(M, "2023-09-30")
    big.ttm_accumulated = lambda mapping, end: Cell(Decimal(101), origins=old.origins, signatures=old.signatures, formula="independent_valid_route")
    cell = big.ttm(M, "2023-09-30")
    assert cell.value == Decimal(100) and cell.calculation["tolerance_assumption"]["units_bound"] is None


def test_route_disagreement_keeps_the_current_document_route_when_configured():
    """v15 route_disagreement_action (B5 of the v14.1 review): 79 of 84 conflicts were the sum of earlier ITR quarters against the YTD
    of the current document; with the key the accumulated route of the current document is kept, labeled, instead of a null cell."""
    from tests.test_ttm_reported_routes import intermediate_rows
    r = intermediate_rows()
    d = docs(r)
    policy = B | {"route_disagreement_action": {"version": "teste", "prefer": "current_document_route"}}
    e = KnowledgeQuarters(r, d, d[-1], comparability_policy=ComparabilityPolicy(policy))
    old = e.ttm(M, "2023-09-30")
    e.ttm_accumulated = lambda mapping, end: Cell(Decimal(130), origins=old.origins, signatures=old.signatures, formula="independent_valid_route")
    cell = e.ttm(M, "2023-09-30")
    assert cell.value == Decimal(130) and not cell.reasons
    assumption = cell.calculation["route_preference_assumption"]
    assert assumption["hypothesis"] == "current_document_route_preferred" and assumption["kept_route"] == "independent_valid_route"
    assert cell.calculation["comparison"] == "conflict_current_document_preferred"
    assert result_metadata(cell, e)["hypothesis_dependent"]
    assert "valid_ttm_routes_disagree" in relative_engine().ttm(M, "2023-09-30").reasons  # without the key: unchanged
    with pytest.raises(ValueError, match="route_disagreement_action"):
        ComparabilityPolicy(B | {"route_disagreement_action": {"version": "x", "prefer": "quarter_sum"}})
