"""Operand restatement is waived only when every operand post-dates it."""
from decimal import Decimal

import pytest

from marketdata.analytics.comparability_policy import DEFAULT, ComparabilityPolicy, result_metadata
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from tests.test_knowledge_quarters import M, docs, row

B = DEFAULT | {"id": "B", "version": "t", "mode": "continuity_hypothesis", "non_operand_revision_action": "warn"}


def q4(action=None, dfp_receipt="2023-03-01"):
    rows = [row("2022-09-30", "2022-01-01", 70, "2022-11-01"),
            # Restated 9M, received before the DFP.
            row("2022-09-30", "2022-01-01", 72, "2023-02-01", version=2),
            row("2022-12-31", "2022-01-01", 100, dfp_receipt)]
    d = docs(rows)
    obs = next(x for x in d if x["reference_date"] == "2022-12-31")
    policy = ComparabilityPolicy(B | ({"operand_revision_action": action} if action else {}))
    engine = KnowledgeQuarters(rows, d, obs, comparability_policy=policy)
    return engine, engine.quarter(M, "2022-12-31")


def test_operand_restatement_blocks_by_default():
    _, cell = q4()
    assert cell.value is None and "accounting_basis_unproven_after_restatement" in cell.reasons
    assert cell.calculation["accounting_basis"]["continuity_not_applied"] == "operand_period_restated"


def test_waived_when_all_operands_postdate_the_restatement():
    engine, cell = q4("waive_if_operands_postdate_revision")
    assert cell.value == Decimal(28) and not cell.reasons
    assumption = cell.calculation["accounting_basis"]["continuity_assumption"]
    assert assumption["waived_operand_revisions_all_operands_postdate"][0]["period"] == ["2022-01-01", "2022-09-30"]
    assert "operands_postdate_restatement" in result_metadata(cell, engine)["calculation_warnings"]


def test_pre_restatement_operand_still_blocks():
    # TTM(1T23) = FY22 + 3M23 - 3M22. The 1T23 ITR restates 3M22 (10 -> 11),
    # but FY22 comes from the earlier DFP: mixing bases stays blocked.
    rows = [row("2022-03-31", "2022-01-01", 10, "2022-05-01"),
            row("2022-12-31", "2022-01-01", 100, "2023-03-01"),
            row("2023-03-31", "2023-01-01", 12, "2023-05-01"),
            row("2022-03-31", "2022-01-01", 11, "2023-05-01", ref="2023-03-31")]
    d = docs(rows)
    obs = next(x for x in d if x["reference_date"] == "2023-03-31")
    policy = ComparabilityPolicy(B | {"operand_revision_action": "waive_if_operands_postdate_revision"})
    cell = KnowledgeQuarters(rows, d, obs, comparability_policy=policy).ttm_accumulated(M, "2023-03-31")
    assert cell.value is None
    assert cell.calculation["accounting_basis"]["continuity_not_applied"] == "operand_period_restated"


def test_invalid_action_rejected():
    with pytest.raises(ValueError):
        ComparabilityPolicy(B | {"operand_revision_action": "always"})
