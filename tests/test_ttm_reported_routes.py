"""A reported exact window and an unavailable decomposition are independent."""
from decimal import Decimal
import pytest
from tests.test_knowledge_quarters import row,docs,engine,M
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters,combine
from marketdata.services.quarterly_research import ratio


def intermediate_rows(total=None):
    # Four explicitly reported quarters in the same available ITR: no inferred
    # continuity and no annual-minus-nine-months identity to validate itself.
    rows=[row(end,start,v,ref='2023-09-30') for end,start,v in [
        ('2022-12-31','2022-10-01',10),('2023-03-31','2023-01-01',20),
        ('2023-06-30','2023-04-01',30),('2023-09-30','2023-07-01',40)]]
    if total is not None:rows.append(row('2023-09-30','2022-10-01',total))
    return rows


def test_reported_year_available_with_restricted_q4_and_dependents():
    rows=[row('2023-09-30','2023-01-01',70),row('2023-12-31','2023-01-01',100)]
    e=engine(rows);q=e.quarter(M,'2023-12-31');t=e.ttm(M,'2023-12-31')
    assert q.value is None and 'accounting_basis_context_insufficient' in q.reasons
    assert t.value==100 and t.origins=={rows[1]['canonical_id']}
    assert not t.reasons and t.formula=='reported_exact_twelve_months'
    assert 'accounting_basis_context_insufficient' in t.calculation['quarter_sum_route']['reasons']
    assert ratio(t,t,'same_unit_ratio').value==1
    assert e.quarter(M,'2023-12-31').value is None  # route selection cannot mutate Q4


@pytest.mark.parametrize('start',['2023-04-01','2022-10-01'])
def test_short_or_long_fiscal_year_is_not_twelve_month_window(start):
    e=engine([row('2023-12-31',start,100)])
    assert e.ttm(M,'2023-12-31').value is None


def test_non_december_exact_annual_window():
    e=engine([row('2023-06-30','2022-07-01',100,document_type='DFP')])
    assert e.ttm(M,'2023-06-30').value==100


def test_annual_document_after_cutoff_never_fills_old_window():
    rows=[row('2023-09-30','2023-07-01',10,'2023-11-01'),
          row('2023-12-31','2023-01-01',100,'2024-03-01')]
    assert engine(rows,0).ttm(M,'2023-12-31').value is None


@pytest.mark.parametrize('reason',['value_conflict','documentary_restriction','accounting_reconciliation_divergence'])
def test_restricted_direct_window_not_bypassed_by_valid_derivation(reason):
    rows=intermediate_rows(100);rows[-1].update(quality_status=reason,analytic_value=None)
    t=engine(rows).ttm(M,'2023-09-30')
    assert t.value is None and reason in t.reasons
    assert t.calculation['quarter_sum_route']['value']=='100'


def test_negative_and_explicit_zero_annual_values_remain_reported():
    for v in [-10,0]:
        t=engine([row('2023-12-31','2023-01-01',v)]).ttm(M,'2023-12-31')
        assert t.value==v and t.formula=='reported_exact_twelve_months'


def test_absent_direct_uses_proven_quarters_and_no_new_shortcut():
    t=engine(intermediate_rows()).ttm(M,'2023-09-30')
    assert t.value==100 and t.formula=='sum_four_consecutive_quarters_at_current_cutoff'
    assert t.calculation['reported_route']['origins']==[]


def test_four_unbridged_quarters_still_insufficient():
    rows=[row('2022-12-31','2022-10-01',10,document_type='ITR'),
          row('2023-03-31','2023-01-01',20),row('2023-06-30','2023-04-01',30),row('2023-09-30','2023-07-01',40)]
    t=engine(rows).ttm(M,'2023-09-30')
    assert t.value is None and 'accounting_basis_context_insufficient' in t.reasons


def test_two_valid_routes_disagree_is_conflict():
    t=engine(intermediate_rows(110)).ttm(M,'2023-09-30')
    assert t.value is None and 'direct_derived_disagreement' in t.reasons
    assert t.calculation['quarter_sum_route']['value']=='100'
    assert t.calculation['reported_route']['value']=='110'


def test_two_valid_routes_agree_keep_reported_dependency_only():
    rows=intermediate_rows(100);t=engine(rows).ttm(M,'2023-09-30')
    assert t.value==100 and t.origins=={rows[-1]['canonical_id']}
    assert t.calculation['comparison']=='reconciled'


def test_annual_comparative_and_growth_still_need_cross_document_evidence():
    rows=[row('2022-12-31','2022-01-01',100,'2023-03-01'),
          row('2023-12-31','2023-01-01',120,'2024-03-01')]
    e=engine(rows);current=e.ttm(M,'2023-12-31');prior=e.ttm(M,'2022-12-31')
    assert current.value==120 and prior.value==100
    growth=e.check_basis(M,[current,prior],ratio(current,prior,'growth'))
    assert growth.value is None and 'accounting_basis_context_insufficient' in growth.reasons
    rows.append(row('2022-12-31','2022-01-01',100,'2024-03-01',ref='2023-12-31'))
    e=engine(rows);a=e.ttm(M,'2023-12-31');b=e.ttm(M,'2022-12-31')
    assert e.check_basis(M,[a,b],ratio(a,b,'growth')).value==Decimal('1.2')


def test_regime_and_mapping_restrictions_still_apply():
    assert engine([row('2023-12-31','2023-01-01',100,consolidated=False)]).ttm(M,'2023-12-31').value is None
    t=engine([row('2023-12-31','2023-01-01',100,account_name='Different concept')]).ttm(M,'2023-12-31')
    assert t.value is None and 'account_definition_not_verified' in t.reasons


def test_gpa_like_incompatible_subtraction_stays_restricted():
    from tests.test_accounting_basis import restatement_rows
    e=engine(restatement_rows());q=e.quarter(M,'2022-12-31')
    assert q.value is None and 'accounting_basis_unproven_after_restatement' in q.reasons
    assert e.ttm(M,'2022-12-31').value==40
