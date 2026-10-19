"""v14 keys: restricted_context_action of the comparability policy and prior_year_balance_after_scope_transition of the basic stage."""
from types import SimpleNamespace

import pytest

from marketdata.analytics.comparability_policy import ComparabilityPolicy, DEFAULT
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.quarterly_research import QuarterlyResearch
from tests.test_knowledge_quarters import docs, row

ASSETS = {"variable": "assets", "kind": "stock", "statements": ["BPA"], "code": "1", "names": ["Defined total"]}


def test_restricted_context_action_is_validated_and_off_by_default():
    ComparabilityPolicy(dict(DEFAULT, restricted_context_action="ignore_when_operands_valid"))
    with pytest.raises(ValueError):
        ComparabilityPolicy(dict(DEFAULT, restricted_context_action="always"))
    assert ComparabilityPolicy(dict(DEFAULT)).settings.get("restricted_context_action", "block") == "block"


def balance_rows():
    """Individual balance only in 2022 (the company consolidated from 2023); consolidated balance in 2023."""
    prior_ind = row("2022-03-31", None, 400, "2022-05-10", statement_type="BPA", account_code="1", consolidated=False)
    current = row("2023-03-31", None, 600, "2023-05-10", statement_type="BPA", account_code="1")
    return [prior_ind, current]


def run(key, rows):
    """QuarterlyResearch.prior_year_individual_balance on a stub service carrying only what the method reads."""
    cfg = {"tolerance_brl": "0.01", "precision_evidence": {}} | ({"prior_year_balance_after_scope_transition": key} if key else {})
    d = docs(rows)
    stub = SimpleNamespace(cfg=cfg, documentary_evidence=None, comparability_policy=ComparabilityPolicy(), _scope_transition_context=(rows, d, []))
    obs = next(x for x in d if x["reference_date"] == "2023-03-31")
    e = KnowledgeQuarters(rows, d, obs)
    current, prior = e.quarter(ASSETS, "2023-03-31"), e.quarter(ASSETS, "2022-03-31")
    return QuarterlyResearch.prior_year_individual_balance(stub, e, ASSETS, "2023-03-31", current, prior)


def test_individual_prior_balance_only_with_the_key_and_labeled():
    assert run(None, balance_rows()) is None
    prior, average = run("individual_hypothesis", balance_rows())
    assert prior.value == 400 and average.value == 500
    assert average.calculation["scope_assumption"]["hypothesis"] == "prior_year_balance_individual_scope"


def test_not_applied_when_a_consolidated_prior_balance_exists():
    rows = balance_rows() + [row("2022-03-31", None, 410, "2023-05-10", ref="2023-03-31", statement_type="BPA", account_code="1")]
    assert run("individual_hypothesis", rows) is None


def test_zero_consolidated_comparative_is_a_placeholder_when_the_individual_balance_exists():
    rows = balance_rows() + [row("2022-03-31", None, 0, "2023-05-10", ref="2023-03-31", statement_type="BPA", account_code="1")]
    prior, average = run("individual_hypothesis", rows)
    assert prior.value == 400 and average.value == 500
    assert average.calculation["scope_assumption"]["zero_comparative_placeholder"] is True
