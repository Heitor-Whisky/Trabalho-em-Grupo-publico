"""Reconcile selected exact accounts, never blanket-approve competing filings."""
from decimal import Decimal
import pytest
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, Cell, combine
from marketdata.services.quarterly_research import QuarterlyResearch
from tests.test_knowledge_quarters import row,docs,M

def example(**other):
    a=row('2023-03-31','2023-01-01',-20,'2023-05-03',document_key='A',canonical_id='a',document_type='DFP')
    b=a|{'document_key':'B','canonical_id':'b','document_type':'ITR'}|other
    rs=[a,b]; ds=docs(rs)
    for d in ds:d['economic_starts']=[r['start_date'] for r in rs if r['document_key']==d['document_key']]
    obs=QuarterlyResearch.observations(ds)[0]
    assert obs['observation_restriction']=='ambiguous_original_documents'
    return KnowledgeQuarters(rs,ds,obs),a,b

def test_identical_exact_reported_negative_survives_concurrent_document():
    e,a,b=example();c=e.apply_observation_restriction(e.quarter(M,'2023-03-31'))
    assert c.value==-20 and c.origins=={'a'} and not c.reasons
    audit=c.calculation['concurrent_document_reconciliation']
    assert audit['pinned_document']=='A' and audit['comparisons'][0]['other_origins']==['b']

@pytest.mark.parametrize('change',[
    {'analytic_value':Decimal(-21)}, {'analytic_value':None},
    {'quality_status':'value_conflict'}, {'consolidated':False},
    {'currency':'USD'},
    {'account_name':'Different economic concept'}, {'account_code':'parent'},
])
def test_contradictory_absent_or_different_counterpart_remains_blocked(change):
    e,_,_=example(**change);c=e.apply_observation_restriction(e.quarter(M,'2023-03-31'))
    assert c.value is None and 'ambiguous_original_documents' in c.reasons

def test_direct_quality_restriction_cannot_be_overridden_by_equal_alternative():
    e,_,_=example();c=Cell(None,{'documentary_restriction'},origins={'a'})
    assert e.apply_observation_restriction(c).value is None
    assert 'documentary_restriction' in c.reasons

def test_zero_reported_is_not_missing():
    e,a,b=example(analytic_value=Decimal(0));e.concurrent_rows[0]['analytic_value']=Decimal(0)
    c=Cell(Decimal(0),origins={'a'},formula='reported')
    assert e.apply_observation_restriction(c).value==0

def test_rejected_unused_alternative_does_not_participate_in_equivalence():
    e,a,b=example();c=combine([Cell(Decimal(-20),origins={'a'}),Cell(None,{'conflict'},origins={'bad'})],[1,0],'reported')
    assert e.apply_observation_restriction(c).value==-20

def test_future_document_does_not_resolve_ambiguous_cutoff():
    e,a,b=example();b['filing_date']='2024-01-01'
    e=KnowledgeQuarters([a,b],docs([a,b]),e.observation)
    assert e.apply_observation_restriction(e.quarter(M,'2023-03-31')).value is None

def test_identical_position_does_not_require_civil_quarter():
    e,a,b=example()
    for r in [a,b]:r.update(end_date='2023-02-28',start_date=None,reference_date='2023-02-28',statement_type='BPA')
    obs=QuarterlyResearch.observations(docs([a,b]))[0]
    e=KnowledgeQuarters([a,b],docs([a,b]),obs)
    c=e.quarter(M|{'kind':'stock','statements':['BPA']},'2023-02-28')
    assert e.apply_observation_restriction(c).value==-20

def test_annual_form_not_publishing_quarter_is_not_competing_measurement():
    e,a,b=example(start_date='2022-04-01')
    c=e.apply_observation_restriction(e.quarter(M,'2023-03-31'))
    assert c.value==-20
    assert c.calculation['concurrent_document_reconciliation']['comparisons'][0]['status']=='other_form_does_not_publish_this_window'
