"""Selection ranks evidence only after candidate scope and value validation."""
from decimal import Decimal
from copy import deepcopy
import pytest
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.comparability_policy import selected_evidence
from tests.test_knowledge_quarters import engine, M, row


def routes(monkeypatch, *, hypothetical_sum=True, mismatch=None):
    e = engine([row('2023-09-30', '2023-01-01', 100)])
    signature = {('same concept', 'consolidated', 'BRL')}
    hypothesis = {'continuity_assumption': {'hypothesis': 'continuity'}}
    quarter = Cell(Decimal(25), origins={'quarter'}, signatures=signature,
                   formula='reported', calculation=hypothesis if hypothetical_sum else {})
    accumulated = Cell(Decimal(100), origins={'annual', 'ytd', 'comparative'},
        signatures=signature, formula='prior_annual_plus_current_ytd_minus_prior_ytd',
        calculation={} if hypothetical_sum else hypothesis)
    if mismatch == 'value': accumulated.value = Decimal(101)
    if mismatch == 'scope': accumulated.signatures = {('different scope',)}
    if mismatch == 'restricted': accumulated.value = None; accumulated.reasons = {'documentary_restriction'}
    monkeypatch.setattr(e, 'reported', lambda *a: Cell())
    monkeypatch.setattr(e, 'quarter', lambda *a: deepcopy(quarter))
    monkeypatch.setattr(e, 'ttm_accumulated', lambda *a: deepcopy(accumulated))
    monkeypatch.setattr(e, 'check_basis', lambda mapping, cells, result: result)
    return e.ttm(M, '2023-09-30')


def test_supported_accumulated_precedes_hypothetical_quarters(monkeypatch):
    result = routes(monkeypatch)
    assert result.value == 100
    assert result.formula == 'prior_annual_plus_current_ytd_minus_prior_ytd'
    assert result.origins == {'annual', 'ytd', 'comparative'}
    assert not any('continuity_assumption' in x for x in selected_evidence(result.calculation))
    assert 'continuity_assumption' in str(result.calculation['quarter_sum_route'])


def test_supported_quarters_precede_hypothetical_accumulated(monkeypatch):
    result = routes(monkeypatch, hypothetical_sum=False)
    assert result.value == 100
    assert result.formula == 'sum_four_consecutive_quarters_at_current_cutoff'
    assert not any('continuity_assumption' in x for x in selected_evidence(result.calculation))


@pytest.mark.parametrize('mismatch,reason', [('value', 'valid_ttm_routes_disagree'),
    ('scope', 'incompatible_account_regime_currency_scale_or_method')])
def test_priority_does_not_override_conflicts_or_equal_values_with_different_scope(monkeypatch, mismatch, reason):
    result = routes(monkeypatch, mismatch=mismatch)
    assert result.value is None and reason in result.reasons


def test_restricted_supported_candidate_cannot_win(monkeypatch):
    result = routes(monkeypatch, mismatch='restricted')
    assert result.value == 100
    assert result.formula == 'sum_four_consecutive_quarters_at_current_cutoff'
    assert any('continuity_assumption' in x for x in selected_evidence(result.calculation))
