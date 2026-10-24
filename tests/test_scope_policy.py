import io
import json
import zipfile
from pathlib import Path
import polars as pl
import pytest
from marketdata.analytics.scope_policy import ScopePolicy, select_reported_scope
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.comparability_policy import result_metadata
from tests.test_knowledge_quarters import row, docs, M
from tests.test_extraction_service import cvm_archive

SETTINGS={'schema_version':1,'version':'test-inherit-v1','mode':'individual_if_no_consolidated_at_period'}

def inventory(rows):
    records=docs(rows)
    for d in records:d['regimes']=list({r['consolidated'] for r in rows if r['document_key']==d['document_key']})
    return records

@pytest.mark.parametrize('value',[0,-20,10])
def test_inherited_individual_keeps_value_scope_and_hypothesis(value):
    r=row('2023-03-31','2023-01-01',value,'2023-05-01',consolidated=False)
    d=inventory([r]);e=KnowledgeQuarters([r],d,d[0],scope_policy=ScopePolicy(SETTINGS));c=e.quarter(M,r['end_date'])
    assert c.value==value and e.consolidated is False
    metadata=result_metadata(c,e)
    assert metadata['scope_inherited'] and metadata['requested_consolidated'] and metadata['source_consolidated'] is False
    assert 'absence_of_consolidated_assumed_absence_of_subsidiaries' in metadata['hypotheses_json']
    assert metadata['hypothesis_dependent']

def test_missing_account_not_missing_consolidated_document():
    r=row('2023-03-31','2023-01-01',10,'2023-05-01',consolidated=False)
    d=inventory([r]);d[0]['regimes']=[True,False]  # Full inventory, unlike mapped projection.
    e=KnowledgeQuarters([r],d,d[0],scope_policy=ScopePolicy(SETTINGS))
    assert e.consolidated is True and e.quarter(M,r['end_date']).value is None
    assert e.scope_resolution['reason']=='consolidated_present_at_period'

def test_future_consolidated_does_not_cancel_known_individual():
    a=row('2023-03-31','2023-01-01',10,'2023-05-01',consolidated=False)
    b=row('2023-03-31','2023-01-01',90,'2024-02-01',version=2)
    d=inventory([a,b]);p=ScopePolicy(SETTINGS)
    first=KnowledgeQuarters([a,b],d,d[0],scope_policy=p)
    latest=KnowledgeQuarters([a,b],d,d[1],scope_policy=p)
    assert first.quarter(M,a['end_date']).value==10 and first.fallback_individual
    assert latest.quarter(M,a['end_date']).value==90 and not latest.fallback_individual

def test_unknown_inventory_is_not_successful_absence_check():
    a=row('2023-03-31','2023-01-01',10,'2023-05-01',consolidated=False);d=docs([a])
    e=KnowledgeQuarters([a],d,d[0],scope_policy=ScopePolicy(SETTINGS))
    assert not e.fallback_individual and e.scope_resolution['reason']=='scope_inventory_unavailable'

def test_preference_uses_other_known_documents_at_same_period():
    a=row('2023-03-31','2023-01-01',10,'2023-05-01',consolidated=False)
    b=row('2023-03-31','2023-01-01',20,'2023-04-30')
    d=inventory([a,b]);assert ScopePolicy(SETTINGS).resolve(d,d[0])['effective_consolidated'] is True

def test_individual_quality_restriction_is_not_removed():
    a=row('2023-03-31','2023-01-01',None,'2023-05-01',consolidated=False,quality_status='value_conflict');d=inventory([a])
    e=KnowledgeQuarters([a],d,d[0],scope_policy=ScopePolicy(SETTINGS));c=e.quarter(M,a['end_date'])
    assert c.value is None and 'value_conflict' in c.reasons

def test_policy_hash_and_explicit_scope_selection():
    assert ScopePolicy().digest!=ScopePolicy(SETTINGS).digest
    assert ScopePolicy(SETTINGS).digest!=ScopePolicy(SETTINGS|{'version':'v2'}).digest
    assert ScopePolicy(SETTINGS).resolve([],{'company_id':'C','reference_date':'2023-03-31'},False)['effective_consolidated'] is False
    with pytest.raises(ValueError):ScopePolicy(SETTINGS|{'mode':'automatic_fuzzy'})

def test_known_annex_updates_inventory_only_when_available(tmp_path):
    from tests.test_documentary_accounts import catalog
    from marketdata.services.documentary_accounts import DocumentaryAccounts
    service=DocumentaryAccounts(catalog(tmp_path,available_date='2024-04-01'))
    base={'document_key':'C|DFP|2023-12-31|1|42','company_id':'C','document_type':'DFP',
        'reference_date':'2023-12-31','filing_version':1,'filing_date':'2024-03-01','regimes':[False],'statements':['DRE']}
    early=service.augment_documents([base],'C','2024-03-01')
    late=service.augment_documents([base],'C','2024-04-01')
    assert early[0]['regimes']==[False] and late[0]['regimes']==[False,True]
    assert base['regimes']==[False]
    assert ScopePolicy(SETTINGS).resolve(early,base)['inherited']
    assert not ScopePolicy(SETTINGS).resolve(late,base|{'filing_date':'2024-04-01'})['inherited']

@pytest.mark.parametrize('mode,cut',[('all',None),('latest',None),('as_of','2024-04-01')])
def test_generic_extraction_inherits_before_statement_filter_and_exports(tmp_path,mode,cut):
    from marketdata.services.extraction_service import ExtractionService
    path=cvm_archive(tmp_path)
    with zipfile.ZipFile(path) as z:members={k:z.read(k) for k in z.namelist()}
    with zipfile.ZipFile(path,'w') as z:
        for k,v in members.items():z.writestr(k.replace('_con_','_ind_'),v.replace(b'DF Consolidado',b'DF Individual'))
    request={'source':'cvm','identifiers':['123'],'start':'2023-01-01','end':'2023-12-31','documents':['dfp'],
        'regime':'consolidated_or_individual','versions':mode,'as_of_date':cut,'statements':['DRE']}
    service=ExtractionService(tmp_path/'out',[tmp_path]);a=service.run(request,offline=True);b=service.run(request,offline=True)
    data=a.tables['statements']
    assert data.height and data['scope_inherited'].all() and not data['consolidated'].any()
    # Each immutable snapshot records its own ingestion time; source values,
    # keys and scope decisions must be idempotent, not the clock timestamp.
    assert data.drop('ingestion_timestamp').equals(b.tables['statements'].drop('ingestion_timestamp'))
    assert a.tables['scope_diagnostics'].height==(2 if mode=='all' else 1)
    with zipfile.ZipFile(io.BytesIO(a.export_bytes('parquet'))) as z:assert 'scope_diagnostics.parquet' in z.namelist()

def test_extraction_inventory_is_not_reduced_to_requested_accounts():
    a=row('2023-03-31','2023-01-01',10,'2023-05-01',consolidated=False)
    c=a|{'consolidated':True,'statement_type':'BPA','account_code':'1','analytic_value':100}
    selected,diagnostic=select_reported_scope(pl.DataFrame([a]),ScopePolicy(SETTINGS),pl.DataFrame([a,c]))
    assert selected.is_empty() and not diagnostic['scope_inherited'][0]

def test_interface_passes_scope_policy_to_shared_service(tmp_path,monkeypatch,inline_jobs):
    from streamlit.testing.v1 import AppTest
    import marketdata.services.derived_regeneration as service
    path=tmp_path/'scope.json';path.write_text(json.dumps(SETTINGS))
    config=tmp_path/'run.json';config.write_text(json.dumps({'output':str(tmp_path/'out'),'scope_policy':str(path)}))
    calls=[]
    monkeypatch.setattr(service,'regenerate',lambda config,policy=None,scope=None:(calls.append((config,policy,scope)) or {'selection_count':1}))
    app=AppTest.from_file(str(Path('ui/app_pages/10_derivados.py').resolve())).run()
    app.text_input(key='derived_config').set_value(str(config)).run()
    assert not app.exception and any('Herança de escopo' in x.value for x in app.info)
    app.button(key='derived_run').click().run()
    assert not app.exception and len(calls)==1 and inline_jobs[0][0]=='regenerate-derived'


DOCUMENTED = {**SETTINGS, 'version': 'test-documented-absence-v2'}


def test_documented_absence_inherits_individual_from_evidence_date():
    a = row('2023-03-31', '2023-01-01', 10, '2023-05-01', consolidated=False)
    d = inventory([a]); d[0]['regimes'] = [False, True]  # zero-filled consolidated template
    key = d[0]['document_key']
    early = ScopePolicy({**DOCUMENTED, 'documented_consolidated_absence': [{'document_key': key, 'evidence_available_date': '2023-05-02'}]})
    on_time = ScopePolicy({**DOCUMENTED, 'documented_consolidated_absence': [{'document_key': key, 'evidence_available_date': '2023-05-01'}]})
    assert early.resolve(d, d[0])['reason'] == 'consolidated_present_at_period'
    r = on_time.resolve(d, d[0])
    assert r['effective_consolidated'] is False and r['inherited'] and r['reason'] == 'documented_consolidated_absence_individual_inherited'
    assert r['documented_consolidated_absence'] == {key: '2023-05-01'}
    e = KnowledgeQuarters([a], d, d[0], scope_policy=on_time)
    assert e.consolidated is False and e.quarter(M, a['end_date']).value == 10


def test_documented_absence_does_not_hide_other_consolidated_documents():
    a = row('2023-03-31', '2023-01-01', 10, '2023-05-01', consolidated=False)
    b = row('2023-03-31', '2023-01-01', 20, '2023-04-30')
    d = inventory([a, b]); d[0]['regimes'] = [False, True]
    p = ScopePolicy({**DOCUMENTED, 'documented_consolidated_absence': [{'document_key': d[0]['document_key'], 'evidence_available_date': '2023-05-01'}]})
    assert p.resolve(d, d[0])['reason'] == 'consolidated_present_at_period'


def test_policy_without_documented_list_resolves_as_before():
    a = row('2023-03-31', '2023-01-01', 10, '2023-05-01', consolidated=False)
    d = inventory([a])
    r = ScopePolicy(SETTINGS).resolve(d, d[0])
    assert r['reason'] == 'no_consolidated_in_known_inventory_individual_inherited' and 'documented_consolidated_absence' not in r


@pytest.mark.parametrize('entries', [[{'document_key': 'k'}], [{'document_key': 'k', 'evidence_available_date': '2023-5-1'}],
                                     [{'document_key': 'k', 'evidence_available_date': '2023-05-01'}] * 2, {'k': '2023-05-01'}])
def test_documented_absence_validation(entries):
    with pytest.raises(ValueError):
        ScopePolicy({**DOCUMENTED, 'documented_consolidated_absence': entries})


def test_series_consistency_reads_the_individual_with_its_own_hypothesis():
    a = row('2011-06-30', '2011-01-01', 10, '2011-08-08', consolidated=False)
    d = inventory([a]); d[0]['regimes'] = [False, True]  # real consolidated, immaterially different
    key = d[0]['document_key']
    entry = {'document_key': key, 'evidence_available_date': '2011-08-08', 'basis': 'série só individual; receita consolidada 0,05% maior'}
    p = ScopePolicy({**DOCUMENTED, 'individual_for_series_consistency': [entry]})
    r = p.resolve(d, d[0])
    assert r['effective_consolidated'] is False and r['hypothesis'] == 'individual_equivalent_for_series_consistency'
    assert r['individual_for_series_consistency'] == {key: '2011-08-08'}
    assert ScopePolicy(DOCUMENTED).resolve(d, d[0])['reason'] == 'consolidated_present_at_period'
    late = ScopePolicy({**DOCUMENTED, 'individual_for_series_consistency': [{**entry, 'evidence_available_date': '2011-08-09'}]})
    assert late.resolve(d, d[0])['reason'] == 'consolidated_present_at_period'
    e = KnowledgeQuarters([a], d, d[0], scope_policy=p)
    metadata = result_metadata(e.quarter(M, a['end_date']), e)
    assert 'individual_equivalent_for_series_consistency' in metadata['hypotheses_json'] and metadata['scope_inherited']


@pytest.mark.parametrize('entries', [[{'document_key': 'k', 'evidence_available_date': '2011-08-08'}],
                                     [{'document_key': 'k', 'basis': 'x', 'evidence_available_date': '2011-8-8'}]])
def test_series_consistency_validation(entries):
    with pytest.raises(ValueError):
        ScopePolicy({**DOCUMENTED, 'individual_for_series_consistency': entries})
    with pytest.raises(ValueError):
        ScopePolicy({**DOCUMENTED, 'documented_consolidated_absence': [{'document_key': 'k', 'evidence_available_date': '2011-08-08'}],
                     'individual_for_series_consistency': [{'document_key': 'k', 'basis': 'x', 'evidence_available_date': '2011-08-08'}]})
