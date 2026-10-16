"""Positive documentary evidence is required; annual scope is not quarter scope."""
from decimal import Decimal
import json
from pathlib import Path
import pytest
from tests.test_knowledge_quarters import row,docs,engine,M
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters


def accumulated_rows(bridge=True):
    r=[row('2022-12-31','2022-01-01',100,'2023-03-01'),
       row('2023-09-30','2023-01-01',90,'2023-11-01'),
       row('2022-09-30','2022-01-01',60,'2023-11-01',ref='2023-09-30')]
    if bridge:r.append(row('2022-09-30','2022-01-01',60,'2023-03-01',ref='2022-12-31'))
    return r


def test_accumulated_valid_bridge_without_quarters():
    r=accumulated_rows();e=engine(r,1);t=e.ttm(M,'2023-09-30')
    assert t.value==130 and t.formula=='prior_annual_plus_current_ytd_minus_prior_ytd'
    assert t.calculation['quarter_sum_route']['value'] is None
    assert t.calculation['accumulated_route']['calculation']['component_values']==['100','90','60']
    assert len(t.origins)==3  # fourth row is bridge evidence, not an arithmetic operand
    assert e.quarter(M,'2023-06-30').value is None


def test_two_ytd_in_one_itr_do_not_prove_prior_dfp_basis():
    t=engine(accumulated_rows(False),1).ttm(M,'2023-09-30')
    assert t.value is None and 'accounting_basis_context_insufficient' in t.reasons


@pytest.mark.parametrize('fault',['overlap','future','currency','regime','missing','quality','irregular'])
def test_accumulated_route_preserves_actual_controls(fault):
    r=accumulated_rows()
    if fault=='overlap':r[-1]['analytic_value']=Decimal(50)
    if fault=='future':r[-1]['filing_date']='2024-03-01';r[-1]['document_key']='later_evidence'
    if fault=='currency':r[0]['currency']='USD'
    if fault=='regime':r[0]['consolidated']=False
    if fault=='missing':r.pop(0)
    if fault=='quality':r[0]['analytic_value']=None;r[0]['quality_status']='documentary_restriction'
    if fault=='irregular':r[0]['start_date']='2022-04-01'
    obs=next(d for d in docs(r) if d['reference_date']=='2023-09-30')
    t=SemanticKnowledgeQuarters(r,docs(r),obs).ttm(M,'2023-09-30')
    assert t.value is None


def test_valid_ttm_routes_divergence_is_visible():
    from tests.test_ttm_reported_routes import intermediate_rows
    from marketdata.analytics.knowledge_quarters import Cell
    e=engine(intermediate_rows());old=e.ttm(M,'2023-09-30')
    # Selection-policy unit test: inject a second already validated route.
    # Underlying derivation/bridge rejection is independently tested above.
    e.ttm_accumulated=lambda mapping,end:Cell(Decimal(101),origins=old.origins,signatures=old.signatures,formula='independent_valid_route')
    t=e.ttm(M,'2023-09-30')
    assert t.value is None and 'valid_ttm_routes_disagree' in t.reasons


def annual_scope(construction=0,discontinued=0):
    d=json.loads(Path('tests/fixtures/indicator_dictionary_round10_current.json').read_text(encoding='utf8'))
    # Reuse account definitions, not research numbers or company identities.
    values={'dda_dva':-5,'dva_own_construction':construction,'dva_gross':100,'dva_retained':-5,'dva_net':95,
            'discontinued_profit':discontinued,'net_profit':10,'continuing_profit':10-discontinued,'ebit':20}
    rows=[]
    for name,value in values.items():
        rule=d['components'][name]
        rows.append(row('2023-12-31','2023-01-01',value,'2024-03-01',account_code=rule['code'],
            account_name=rule['names'][0],statement_type=rule['statements'][0]))
    d['dda_scope_validations']=[]
    return rows,d


def calculator(rows,d):
    e=SemanticKnowledgeQuarters(rows,docs(rows),next(x for x in docs(rows) if x['reference_date']=='2023-12-31'))
    return ResearchIndicators(e,d)


def test_reported_annual_dda_does_not_require_unavailable_quarters():
    rows,d=annual_scope();a=calculator(rows,d)
    assert a.component('dda_dva','2023-12-31',False).value is None
    dda=a.result_dda('2023-12-31',True)
    assert dda.value==5 and dda.calculation['scope_route']=='reported_annual_window'
    assert a.calculate('2023-12-31')['ebitda_ttm'].value==25


@pytest.mark.parametrize('fault',['construction','discontinued','missing','retention','quality','interim_construction','interim_discontinued','dfc_divergence'])
def test_annual_dda_does_not_bypass_known_scope_or_source_conflicts(fault):
    rows,d=annual_scope()
    if fault=='construction':rows[1]['analytic_value']=Decimal(2)
    if fault=='discontinued':rows[5]['analytic_value']=Decimal(2)
    if fault=='missing':rows.pop(1)
    if fault=='retention':rows[3]['analytic_value']=Decimal(-6)
    if fault=='quality':rows[0]['quality_status']='value_conflict';rows[0]['analytic_value']=None
    if fault.startswith('interim'):
        base=rows[1 if fault=='interim_construction' else 5]
        rows.append(row('2023-06-30','2023-01-01',2,'2023-08-01',account_code=base['account_code'],account_name=base['account_name'],statement_type=base['statement_type']))
    if fault=='dfc_divergence':
        rule=d['components']['dda_dfc_candidate']
        rows.append(row('2023-12-31','2023-01-01',3,'2024-03-01',account_code='6.01.01.01',account_name=rule['names'][0],statement_type=rule['statements'][0]))
    assert calculator(rows,d).result_dda('2023-12-31',True).value is None


def test_quarterly_dda_does_not_waive_missing_structural_reconciliation():
    rows, d = annual_scope()
    rule_dda = d['components']['dda_dva']
    rule_gross = d['components']['dva_gross']
    rule_ret = d['components']['dva_retained']
    rule_const = d['components']['dva_own_construction']
    rule_disc = d['components']['discontinued_profit']
    rule_ebit = d['components']['ebit']
    # 4Q dda_dva is -5 (sign is -1 in rule, so analytic value becomes 5)
    rows.append(row('2023-12-31', '2023-10-01', -5, '2024-03-01', account_code=rule_dda['code'],
                    account_name=rule_dda['names'][0], statement_type=rule_dda['statements'][0]))
    rows.append(row('2023-12-31', '2023-10-01', -5, '2024-03-01', account_code=rule_ret['code'],
                    account_name=rule_ret['names'][0], statement_type=rule_ret['statements'][0]))
    rows.append(row('2023-12-31', '2023-10-01', 20, '2024-03-01', account_code=rule_gross['code'],
                    account_name=rule_gross['names'][0], statement_type=rule_gross['statements'][0]))
    rows.append(row('2023-12-31', '2023-10-01', 0, '2024-03-01', account_code=rule_const['code'],
                    account_name=rule_const['names'][0], statement_type=rule_const['statements'][0]))
    rows.append(row('2023-12-31', '2023-10-01', 0, '2024-03-01', account_code=rule_disc['code'],
                    account_name=rule_disc['names'][0], statement_type=rule_disc['statements'][0]))
    rows.append(row('2023-12-31', '2023-10-01', 20, '2024-03-01', account_code=rule_ebit['code'],
                    account_name=rule_ebit['names'][0], statement_type=rule_ebit['statements'][0]))
    # Net is absent: a reported D&A candidate is retained, but equal retention
    # alone cannot certify its result scope (the documented production contract).
    c = calculator(rows, d)
    dda_q = c.result_dda('2023-12-31', False)
    assert dda_q.value is None
    assert 'DVA_structure_not_reconciled' in dda_q.reasons
    assert c.component('dda_dva','2023-12-31',False).value == 5
    out = c.calculate('2023-12-31')
    assert out['ebitda_quarter'].value is None
    assert out['ebit_quarter'].value == 20
