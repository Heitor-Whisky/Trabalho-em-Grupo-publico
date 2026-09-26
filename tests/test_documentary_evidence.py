from copy import deepcopy
from decimal import Decimal
import json
import pytest
from marketdata.analytics.documentary_evidence import DocumentaryEvidence,source_identity
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from tests.test_knowledge_quarters import M,docs
from tests.test_ttm_accumulated_scope import accumulated_rows


def fixture():
    rows=accumulated_rows(False);dd=docs(rows);obs=next(x for x in dd if x['reference_date']=='2023-09-30')
    cat={'schema_version':1,'version':'review-1','findings':[{
        'id':'one','company_id':obs['company_id'],'concept':M['variable'],
        'conclusion':'supported','operation':'prior_annual_plus_current_ytd_minus_prior_ytd',
        'observation_document':obs['document_key'],'period_start':'2022-10-01','period_end':'2023-09-30',
        'available_date':obs['filing_date'],'reviewed_at':'2026-09-18','nature':'documentary_review',
        'rationale':'Explicit scoped review fixture','limits':'Only these three source rows, not growth or other quarters',
        'sources':[{'uri':'https://issuer.example/report','locator':'note 2, page 8','available_date':obs['filing_date'],'availability_basis':'filing registry'}],
        'conflicts':[],'operands':[source_identity(r) for r in rows]}]}
    return rows,dd,obs,cat


def calc(rows,dd,obs,cat):
    return KnowledgeQuarters(rows,dd,obs,documentary_evidence=DocumentaryEvidence(cat)).ttm(M,'2023-09-30')


def test_exact_external_scope_works_without_impossible_reported_period_bridge():
    r,d,o,c=fixture();t=calc(r,d,o,c)
    assert t.value==Decimal(130)
    basis=t.calculation['accumulated_route']['calculation']['accounting_basis']
    assert basis['status']=='externally_supported_exact_scope'
    assert basis['external_documentary_evidence']['matches'][0]['reviewed_at']=='2026-09-18'
    e=KnowledgeQuarters(r,d,o,documentary_evidence=DocumentaryEvidence(c))
    assert e.quarter(M,'2022-12-31').value is None
    assert calc(r,d,o,c).value==t.value


@pytest.mark.parametrize('fault',['future','version','concept','window','observation','operation','currency','scale','scope','value','inconclusive','conflict'])
def test_boundaries_and_unresolved_evidence_do_not_release(fault):
    r,d,o,c=fixture();f=c['findings'][0]
    if fault=='future':f['available_date']='2024-01-01'
    elif fault=='version':f['operands'][0]['filing_version']+=1
    elif fault=='concept':f['concept']='different_concept'
    elif fault=='window':f['period_start']='2022-09-01'
    elif fault=='observation':f['observation_document']='other_document'
    elif fault=='operation':f['operation']='sum_four_consecutive_quarters_at_current_cutoff'
    elif fault=='currency':f['operands'][0]['currency']='USD'
    elif fault=='scale':f['operands'][0]['analytical_scale']='UNIDADE'
    elif fault=='scope':f['operands'][0]['consolidated']=False
    elif fault=='value':f['operands'][0]['value']='101'
    elif fault=='inconclusive':f['conclusion']='inconclusive'
    else:f['conflicts']=['Unresolved note conflict']
    assert calc(r,d,o,c).value is None


def test_external_approval_never_overrides_known_overlapping_conflict():
    r,d,o,c=fixture()
    from tests.test_knowledge_quarters import row
    r.append(row('2022-09-30','2022-01-01',50,'2023-03-01',ref='2022-12-31'))
    t=calc(r,docs(r),o,c)
    assert t.value is None and 'incompatible_comparative_accounting_basis' in t.reasons


def test_contradictory_reviews_are_not_selected_by_order():
    r,d,o,c=fixture();other=deepcopy(c['findings'][0]);other.update(id='opposite',conclusion='incompatible')
    c['findings'].append(other)
    for order in [c['findings'],list(reversed(c['findings']))]:
        c['findings']=order;t=calc(r,d,o,c)
        assert t.value is None and 'conflicting_external_documentary_evidence' in t.reasons


def test_quality_null_is_never_replaced_by_curated_numeric_value():
    r,d,o,c=fixture();r[0]['quality_status']='documentary_restriction'
    assert calc(r,d,o,c).value is None


def test_restatement_needs_explicit_exact_reconciliation_and_cannot_be_waived():
    from tests.test_knowledge_quarters import row
    r,d,o,c=fixture()
    r.append(row('2022-09-30','2022-01-01',50,'2022-11-01'))
    d=docs(r);t=calc(r,d,o,c)
    assert t.value is None
    basis=t.calculation['accumulated_route']['calculation']['accounting_basis']
    revisions=basis['revisions'];assert revisions
    c['findings'][0]['reconciled_revisions']=[{'revision':v,'rationale':'Synthetic note reconciles original versus restated YTD; annual already uses restated scope','source_indices':[0]} for v in revisions]
    assert calc(r,d,o,c).value==130
    c['findings'][0]['reconciled_revisions'][0]['revision']['old_value']='49'
    assert calc(r,d,o,c).value is None


def test_negative_valid_value_and_dependency_propagation():
    from marketdata.analytics.knowledge_quarters import Cell
    from marketdata.analytics.advanced_indicators import ratio
    r,d,o,c=fixture();r[1]['analytic_value']=Decimal(-90)
    c['findings'][0]['operands']=[source_identity(x) for x in r]
    t=calc(r,d,o,c);assert t.value==Decimal(-50)
    assert ratio(t,Cell(Decimal(10)),'margin').value==Decimal(-5)
    c['findings'][0]['conclusion']='inconclusive'
    assert ratio(calc(r,d,o,c),Cell(Decimal(10)),'margin').value is None


def test_missing_receipt_date_cannot_apply_evidence():
    r,d,o,c=fixture();o['filing_date']=None
    assert calc(r,d,o,c).value is None


@pytest.mark.parametrize('fault',['duplicate','wildcard','missing_source','future_source','missing_operand'])
def test_catalog_contract_is_validated(fault):
    _,_,_,c=fixture();f=c['findings'][0]
    if fault=='duplicate':c['findings'].append(deepcopy(f))
    elif fault=='wildcard':f['company_id']='*'
    elif fault=='missing_source':f['sources'][0].pop('locator')
    elif fault=='future_source':f['sources'][0]['available_date']='2025-01-01'
    else:f['operands'][0].pop('account_name')
    with pytest.raises(ValueError):DocumentaryEvidence(c)


def test_service_config_loads_shared_catalog_and_versions_cache(tmp_path):
    from marketdata.services.quarterly_research import QuarterlyResearch
    _,_,_,c=fixture();source=tmp_path/'evidence.json';source.write_text(json.dumps(c))
    dictionary=tmp_path/'dictionary.json';dictionary.write_text(json.dumps({'version':'test','accounts':[]}))
    config=tmp_path/'config.json';config.write_text(json.dumps({'input':str(tmp_path/'raw'),'output':str(tmp_path/'out'),'dictionary':str(dictionary),'documentary_evidence':str(source)}))
    a=QuarterlyResearch(config);assert a.documentary_evidence.catalog['version']=='review-1'
    c['version']='review-2';source.write_text(json.dumps(c));b=QuarterlyResearch(config)
    assert a.code!=b.code


def test_orchestrator_pins_catalog_content_not_only_its_path(tmp_path,monkeypatch):
    import polars as pl
    from marketdata.services import derived_regeneration as dr
    class Engine:
        def __init__(self,path):pass
        def observations(self,rows):return rows
        def transform(self,rows,documents,obs):
            return [obs|{'variable':'revenue_ttm','value':1.,'status':'test','reasons':[]}]
    monkeypatch.setattr(dr,'ENGINES',{'fake':Engine})
    catalog=tmp_path/'catalog.json';catalog.write_text('{"version":"one"}')
    selection=tmp_path/'selection.parquet';pl.DataFrame({'company_id':['C']}).write_parquet(selection)
    docs_path=tmp_path/'docs.parquet'
    pl.DataFrame({'company_id':['C'],'reference_date':['2023-09-30'],'knowledge_date':['2023-11-01'],
                  'observation_document':['D'],'consolidated':[True]}).write_parquet(docs_path)
    accounts=tmp_path/'accounts.parquet';pl.DataFrame({'company_id':['C']}).write_parquet(accounts)
    stage=tmp_path/'stage.json';stage.write_text(json.dumps({'documentary_evidence':str(catalog)}))
    config=tmp_path/'config.json';config.write_text(json.dumps({'output':str(tmp_path/'out'),
        'selection':str(selection),'documents':str(docs_path),
        'stages':[{'name':'basic','engine':'fake','config':str(stage),'accounts':str(accounts)}],
        'integration':{'current':'basic','additional':{}}}))
    dr.regenerate(config)
    assert dr.regenerate(config)['stages'][0]['reused']==1
    catalog.write_text('{"version":"two"}')
    with pytest.raises(ValueError,match='inputs/code changed'):dr.regenerate(config)
