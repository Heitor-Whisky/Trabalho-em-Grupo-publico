from decimal import Decimal
from types import SimpleNamespace
import pytest
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.knowledge_quarters import Cell
from marketdata.analytics.advanced_indicators import unavailable
from test_knowledge_quarters import row,docs


def member(code,label):
    return dict(company_id='C',consolidated=True,statement='DRE',code=code,description=label,start='2023-01-01',end='2023-12-31',
        concept='capex',status='validated',source='document p1',justification='same cash acquisition scope',mapping_id=code+label,version='v1',composition='single_total')


def test_semantic_code_change_quarter_ttm_and_original_lineage():
    rows=[row('2023-03-31','2023-01-01',10,account_code='a',account_name='Old'),row('2023-06-30','2023-01-01',30,account_code='b',account_name='New'),
          row('2023-09-30','2023-01-01',60,account_code='b',account_name='New'),row('2023-12-31','2023-01-01',100,account_code='b',account_name='New')]
    rows += [row(r['end_date'],r['start_date'],r['analytic_value'],ref='2023-12-31',account_code=r['account_code'],account_name=r['account_name']) for r in rows[:3]]
    e=SemanticKnowledgeQuarters(rows,docs(rows),docs(rows)[-1])
    m=dict(variable='semantic:capex',code='concept:capex',names=['capex'],kind='flow',semantic_members=[member('a','Old'),member('b','New')])
    q=e.quarter(m,'2023-06-30');assert q.value==20 and len(q.origins)==2
    assert e.ttm(m,'2023-12-31').value==100
    assert q.calculation['inputs'][1]['semantic_sources'][0]['account_code']=='a'


def test_old_ambiguous_comparative_does_not_contaminate_latest_available_source():
    old=row('2023-03-31','2023-01-01',10,'2023-05-01',account_code='a',account_name='Old')
    duplicate=old|dict(account_code='b',account_name='New',canonical_id='duplicate')
    current=row('2023-06-30','2023-01-01',30,'2023-08-01',account_code='b',account_name='New')
    comparative=current|dict(end_date='2023-03-31',analytic_value=Decimal(10),canonical_id='current_comparative')
    rows=[old,duplicate,current,comparative];e=SemanticKnowledgeQuarters(rows,docs(rows),docs([current])[0])
    mapping=dict(variable='semantic:capex',code='concept',names=['concept'],kind='flow',semantic_members=[member('a','Old'),member('b','New')])
    result=e.reported(mapping,'2023-01-01','2023-03-31')
    assert result.value==10 and result.origins=={'current_comparative'}


@pytest.mark.parametrize('change',['overlap','unvalidated','future','regime','currency','scope'])
def test_semantic_mapping_does_not_bypass_real_restrictions(change):
    rows=[row('2023-03-31','2023-01-01',10,'2023-05-01',account_code='a',account_name='Old'),
          row('2023-06-30','2023-01-01',30,'2023-08-01',account_code='b',account_name='New')]
    members=[member('a','Old'),member('b','New')]
    if change=='overlap':rows.append(rows[-1]|dict(account_code='a',account_name='Old',canonical_id='another'))
    if change=='unvalidated':members[1]['status']='pending'
    if change=='future':rows[0]['filing_date']='2024-01-01'
    if change=='regime':rows[0]['consolidated']=False
    if change=='currency':rows[0]['currency']='USD'
    if change=='scope':members[1]['end']='2023-03-31'
    e=SemanticKnowledgeQuarters(rows,docs(rows),docs(rows)[1]);m=dict(variable='x',code='concept',names=['concept'],kind='flow',semantic_members=members)
    assert e.quarter(m,'2023-06-30').value is None


def dda_engine(values):
    engine=SimpleNamespace(rows=[],tolerance=Decimal('.01'),observation={'company_id':'C'})
    a=ResearchIndicators(engine,dict(components={},dda_policy_source='CPC plus structural checks'))
    a.component=lambda name,end,ttm=False: Cell(Decimal(str(values[name])),formula=name) if values.get(name) is not None else unavailable('absent')
    return a


@pytest.mark.parametrize('construction',[None,1,-1])
def test_capitalized_or_unknown_own_construction_does_not_become_result_dda(construction):
    values=dict(dda_dva=5,dva_own_construction=construction,dva_gross=100,dva_retained=-5,dva_net=95,continuing_profit=10,net_profit=10)
    assert dda_engine(values).result_dda('2023-03-31',False).value is None


def test_documented_dda_scope_is_bound_to_document_values_and_not_a_discrepancy_waiver():
    values=dict(dda_dva=5,ebit=10,dva_own_construction=2,dva_gross=100,dva_retained=-5,dva_net=95,continuing_profit=10,net_profit=10)
    a=dda_engine(values);a.engine.observation['document_key']='D1'
    evidence=dict(company_id='C',document_key='D1',period_end='2023-03-31',ttm=False,consolidated=True,
                  dda='5',ebit='10',status='validated',source='reported EBITDA bridge p5',justification='same result scope')
    a.dictionary['dda_scope_validations']=[evidence]
    assert a.result_dda('2023-03-31',False).value==5
    evidence['document_key']='D2';assert a.result_dda('2023-03-31',False).value is None
    evidence['document_key']='D1';evidence['dda']='6';assert a.result_dda('2023-03-31',False).value is None
    evidence['dda']='5';values['dda_dfc_candidate']=4;assert a.result_dda('2023-03-31',False).value is None


def test_dda_single_valid_source_and_known_divergence():
    values=dict(dda_dva=5,dva_own_construction=0,dva_gross=100,dva_retained=-5,dva_net=95,discontinued_profit=0,continuing_profit=10,net_profit=10)
    a=dda_engine(values)
    assert a.result_dda('2023-03-31',False).value==5
    values['dda_dfc_candidate']=3
    assert a.result_dda('2023-03-31',False).value is None
    values['dda_rou_candidate']=2
    assert a.result_dda('2023-03-31',False).value==5


def test_absent_discontinued_needs_statement_reconciliation():
    values=dict(dda_dva=5,dva_own_construction=0,dva_gross=100,dva_retained=-5,dva_net=95,continuing_profit=10,net_profit=10)
    a=dda_engine(values);assert a.result_dda('2023-03-31',False).value==5
    values['net_profit']=None;assert a.result_dda('2023-03-31',False).value is None


def test_dda_other_retention_is_not_depreciation():
    values=dict(dda_dva=5,dva_own_construction=0,dva_gross=100,dva_retained=-7,dva_net=93,discontinued_profit=0)
    assert dda_engine(values).result_dda('2023-03-31',False).value is None


def test_known_dva_reconciliation_conflict_cannot_be_waived_by_retention_equality():
    values=dict(dda_dva=5,dva_own_construction=0,dva_gross=100,dva_retained=-5,dva_net=90,
                discontinued_profit=0,continuing_profit=10,net_profit=10)
    assert dda_engine(values).result_dda('2023-03-31',False).value is None


def test_exact_annual_scope_uses_proven_normalized_dimension_not_print_scale():
    a=dda_engine({})
    a.engine.rows=[dict(canonical_id=str(i),company_id='C',consolidated=True,currency='REAL',scale=scale,
        comparison_scale='NORMALIZED_BRL',start_date='2023-01-01',end_date='2023-12-31',
        document_key='D',quality_status='available') for i,scale in enumerate(['MIL','MILHAO'])]
    cells=[Cell(Decimal(5),origins={'0'}),Cell(Decimal(10),origins={'1'})]
    assert a._reported_window(cells,'2023-12-31')
    a.engine.rows[1].pop('comparison_scale')
    assert not a._reported_window(cells,'2023-12-31')


def stock_engine(tax_method='effective_total'):
    e=SimpleNamespace(rows=[],breaks=(),tolerance=Decimal('.01'),observation={'company_id':'C'})
    d=dict(components={'cash':{'code':'cash'}},principal_debt_variant='with_leases',restricted_cash_words=[],
        features={'independent_financial_debt':True},research_tax_policy={'method':tax_method,'source':'primary methodology'})
    a=ResearchIndicators(e,d)
    values=dict(debt_short=10,debt_long=20,cash=5,equity=100,ebit=20,revenue=100,cfo=15,profit_before_tax=10,income_tax=-2,
                dda_dva=5,dda_dfc_candidate=5,discontinued_profit=0,capex_ppe=3,capex_intangible=2)
    a.component=lambda name,end,ttm=False:Cell(Decimal(str(values[name])),formula=name) if name in values else unavailable('missing:'+name)
    return a,values


def test_unknown_leases_do_not_block_defined_financial_total_or_research_roic():
    a,_=stock_engine();out=a.calculate('2023-12-31')
    assert out['gross_debt_with_leases'].value is None
    assert out['gross_debt_without_leases'].value is None
    assert out['financial_debt_identified'].value==30
    assert out['net_debt_ebitda_identified'].value==1
    assert out['roic_research'].value==Decimal('.128')
    assert out['roic'].value is None and out['roic_proxy'].value is None


@pytest.mark.parametrize('pbt,tax',[(0,-2),(-10,-2),(10,2),(10,-12)])
def test_research_tax_does_not_clip_or_use_silent_normative_fallback(pbt,tax):
    a,v=stock_engine();v['profit_before_tax']=pbt;v['income_tax']=tax
    out=a.calculate('2023-12-31');assert out['roic_research'].value is None and out['research_tax_rate'].value is None


def test_normative_requires_explicit_scope_and_rate():
    a,_=stock_engine('normative');assert a.calculate('2023-12-31')['roic_research'].value is None
    a.dictionary['research_tax_policy'].update(companies=['C'],rate='.25')
    assert a.calculate('2023-12-31')['roic_research'].value==Decimal('.12')


def test_cash_with_investments_adds_line_1_01_02_only_when_the_dictionary_asks_and_never_as_zero():
    a,values=stock_engine();out=a.calculate('2023-12-31')
    assert 'cash_and_investments' not in out and 'net_debt_identified_with_investments' not in out
    a.dictionary['features']['cash_with_investments']=True
    values['short_term_investments']=7;out=a.calculate('2023-12-31')
    assert out['cash_and_investments'].value==12 and out['net_debt_identified_with_investments'].value==18
    assert out['net_debt_identified'].value==25
    del values['short_term_investments'];out=a.calculate('2023-12-31')
    assert out['cash_and_investments'].value is None and out['net_debt_identified_with_investments'].value is None
    assert out['net_debt_identified'].value==25


def test_cash_taken_from_the_cash_flow_does_not_count_the_investments_twice(monkeypatch):
    from marketdata.analytics import balance_evidence
    a,values=stock_engine();a.dictionary['features']['cash_with_investments']=True
    values['short_term_investments']=7;before=a.calculate('2023-12-31')
    swap=lambda engine,dictionary,rules,cells,end:cells|{'cash':Cell(cells['cash'].value+7,set(),cells['cash'].origins,cells['cash'].signatures,balance_evidence.CASH,
        {'method':balance_evidence.CASH})}
    monkeypatch.setattr(balance_evidence,'apply',swap);out=a.calculate('2023-12-31')
    assert out['cash'].value==12 and out['net_debt_identified'].value==18
    assert out['cash_and_investments'].value==before['cash_and_investments'].value==12
    assert out['net_debt_identified_with_investments'].value==before['net_debt_identified_with_investments'].value==18


def test_the_dictionary_of_30_11_reads_the_fixed_line_1_01_02():
    import json
    from pathlib import Path
    d=json.loads(Path('versionado/audits/contas_20261130/current_dictionary_20261130.json').read_text('utf8'))
    rule=d['components']['short_term_investments']
    assert rule['code']=='1.01.02' and rule['statements']==['BPA'] and d['features']['cash_with_investments']
    old=json.loads(Path('versionado/audits/ebitda_dfc_20261129/current_dictionary_20261129.json').read_text('utf8'))
    assert {k:v for k,v in d['components'].items() if k!='short_term_investments'}==old['components']
