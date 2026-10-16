"""Cross-row TTM growth: a separate column, never a replacement of the at-cutoff YoY."""
from decimal import Decimal

import pytest

from marketdata.services.panel_growth import HYPOTHESIS, apply_cross_row_ratios

RULE = {"variable": "revenue_ttm_yoy_panel", "numerator": "revenue_ttm", "lag_quarters": 4,
        "at_cutoff_variable": "revenue_ttm_yoy", "prior_at_cutoff_variable": "revenue_ttm_prior_year_at_current_cutoff"}
SETTINGS = {"schema_version": 1, "version": "test-v1", "rules": [RULE]}


def cell(variable, ref, value, knowledge, **kw):
    return {"company_id": "A", "reference_date": ref, "variable": variable, "knowledge_date": knowledge,
            "value": None if value is None else float(value), "value_decimal": None if value is None else str(value),
            "reasons": [] if value is not None else ["missing_or_restricted_component"], "unit": "BRL",
            "consolidated": True, "observation_document": "doc" + ref, "canonical_components": ["c" + ref],
            "component_documents": ["doc" + ref], "hypotheses_json": "[]", "calculation_json": "{}", **kw}


def index(prior=100, current=120, prior_known="2016-05-01", current_known="2017-05-01", **kw):
    rows = [cell("revenue_ttm", "2016-03-31", prior, prior_known, result_available_from=prior_known),
            cell("revenue_ttm", "2017-03-31", current, current_known, **kw),
            cell("revenue_ttm_yoy", "2017-03-31", None, current_known, reasons=["accounting_basis_unproven_after_restatement"]),
            cell("revenue_ttm_prior_year_at_current_cutoff", "2017-03-31", 104, current_known)]
    out = {}
    for r in rows:
        out.setdefault((r["company_id"], r["reference_date"]), {})[r["variable"]] = r
    return out


def result(rows, ref="2017-03-31"):
    return next(r for r in rows if r["reference_date"] == ref)


def test_growth_from_two_panel_ttms_with_alerts():
    rows = apply_cross_row_ratios(index(), SETTINGS)
    r = result(rows)
    assert Decimal(r["value_decimal"]) == Decimal("0.2") and r["reasons"] == []
    assert r["variable"] == "revenue_ttm_yoy_panel" and r["unit"] == "ratio"
    assert r["yoy_basis_alert"] == ["accounting_basis_unproven_after_restatement"]
    assert Decimal(r["yoy_restatement_gap"]) == Decimal("0.04")
    assert HYPOTHESIS in r["hypotheses_json"] and r["hypothesis_dependent"] is True
    assert r["result_available_from"] == "2017-05-01" and r["result_known_at_observation_cutoff"] is True
    # The first observation has no t-4 row: an explicit reason, not a silent skip.
    assert result(rows, "2016-03-31")["reasons"] == ["cross_row_prior_observation_absent"]


def test_at_cutoff_variable_is_untouched():
    idx = index()
    apply_cross_row_ratios(idx, SETTINGS)
    assert idx[("A", "2017-03-31")]["revenue_ttm_yoy"]["value"] is None


@pytest.mark.parametrize("prior,reason", [(0, "nonpositive_denominator"), (None, "missing_or_restricted_component")])
def test_invalid_denominator(prior, reason):
    r = result(apply_cross_row_ratios(index(prior=prior), SETTINGS))
    assert r["value"] is None and reason in r["reasons"]


def test_scope_mismatch_blocks():
    idx = index()
    idx[("A", "2016-03-31")]["revenue_ttm"]["consolidated"] = False
    assert "cross_row_scope_mismatch" in result(apply_cross_row_ratios(idx, SETTINGS))["reasons"]


def test_prior_known_after_current_cutoff_is_flagged_not_hidden():
    r = result(apply_cross_row_ratios(index(prior_known="2017-06-01"), SETTINGS))
    assert r["value"] is not None and r["result_available_from"] == "2017-06-01"
    assert r["result_known_at_observation_cutoff"] is False


def test_invalid_settings():
    with pytest.raises(ValueError):
        apply_cross_row_ratios(index(), {"schema_version": 1, "rules": [RULE]})


def test_contract_adds_cross_row_rows_after_integration():
    import polars as pl
    from marketdata.services.analytical_contract import apply_contract
    rows = [r for group in index().values() for r in group.values()]
    out, _ = apply_contract(pl.DataFrame(rows, infer_schema_length=None),
                            {"schema_version": 1, "version": "c", "cross_row_ratios": SETTINGS})
    growth = out.filter(pl.col("variable") == "revenue_ttm_yoy_panel").sort("reference_date")
    assert growth.height == 2 and growth["value_decimal"][1] == "0.2"
    assert out.filter(pl.col("variable") == "revenue_ttm_yoy")["value"].null_count() == 1
