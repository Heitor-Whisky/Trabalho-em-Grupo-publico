from pathlib import Path
import json,hashlib
from decimal import Decimal
import pytest
from marketdata.services.documentary_accounts import DocumentaryAccounts
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from tests.test_knowledge_quarters import M,row,docs

def catalog(tmp_path,**change):
    src=tmp_path/'official.pdf';src.write_bytes(b'test exact reported table')
    r=dict(id='r',company_id='C',document_key='C|DFP|2023-12-31|1|42',filing_version=1,filing_date='2024-03-01',
        start_date='2023-10-01',end_date='2023-12-31',statement_type='DRE',account_code='x',account_name='Defined total',
        consolidated=True,currency='REAL',scale='MIL',value_original='-20',factor_to_brl='1000',
        available_date='2024-03-01',reviewed_at='2026-09-19',status='validated',definition='Exact unadjusted reported flow',
        source=dict(uri='https://official.example/42',local_file=str(src),sha256=hashlib.sha256(src.read_bytes()).hexdigest(),locator='p1 Q4',availability_basis='same filing annex'))|change
    p=tmp_path/'catalog.json';p.write_text(json.dumps(dict(schema_version=1,version='v1',records=[r])),encoding='utf8')
    return p

def engine(p):
    svc=DocumentaryAccounts(p)
    a=row('2023-12-31','2023-01-01',100,'2024-03-01',document_key='C|DFP|2023-12-31|1|42')
    rs=svc.augment([a]);return svc,KnowledgeQuarters(rs,docs([a]),docs([a])[0]),rs

def test_reported_note_quarter_preserved_with_missing_nine_months(tmp_path):
    svc,e,rs=engine(catalog(tmp_path));c=e.quarter(M,'2023-12-31')
    assert c.value==-20000 and 'documentary_reported_sources' in c.calculation
    assert e.ttm(M,'2023-12-31').value==100
    assert len(svc.augment(rs))==len(rs)


def test_documentary_context_can_add_missing_version_without_changing_observations(tmp_path):
    svc=DocumentaryAccounts(catalog(tmp_path))
    old=[];new=svc.augment_documents(old,'C')
    assert old==[] and len(new)==1 and new[0]['document_context_source']=='reviewed_partial_documentary_accounts'
    assert svc.augment_documents(new,'C')==new
    assert svc.augment_documents(old,'OTHER')==[]
    altered=[new[0]|{'filing_date':'2024-02-01'}]
    with pytest.raises(ValueError,match='metadata'):
        svc.augment_documents(altered,'C')
    current=row('2024-03-31','2024-01-01',10,'2024-05-01')
    rows=svc.augment([current]);ds=svc.augment_documents(docs([current]),'C')
    e=KnowledgeQuarters(rows,ds,docs([current])[0])
    assert e.quarter(M,'2023-12-31').value==-20000
    # A cut before the preserved source was public cannot see this value.
    early=docs([current])[0]|{'filing_date':'2024-02-01'}
    assert KnowledgeQuarters(rows,ds,early).quarter(M,'2023-12-31').value is None

@pytest.mark.parametrize('change',[
    dict(available_date='2024-04-01'),dict(consolidated=False),dict(status='pending'),
    dict(start_date='2023-11-01'),dict(account_code='other'),
])
def test_late_wrong_scope_window_or_pending_cannot_fill_quarter(tmp_path,change):
    _,e,_=engine(catalog(tmp_path,**change));assert e.quarter(M,'2023-12-31').value is None

def test_competing_reported_value_is_not_overwritten(tmp_path):
    svc,e,rs=engine(catalog(tmp_path));rs.append(row('2023-12-31','2023-10-01',999,'2024-03-01',document_key='C|DFP|2023-12-31|1|42',canonical_id='csv-quarter'))
    e=KnowledgeQuarters(rs,docs(rs),docs(rs)[0]);c=e.quarter(M,'2023-12-31')
    assert c.value is None and 'contemporaneous_candidates_disagree' in c.reasons

def test_hash_validation_and_zero_are_explicit(tmp_path):
    p=catalog(tmp_path,value_original='0');svc,e,_=engine(p);assert e.quarter(M,'2023-12-31').value==0
    (tmp_path/'official.pdf').write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash'):DocumentaryAccounts(p)


def test_reported_millions_preserve_original_and_normalize_once(tmp_path):
    svc,e,_=engine(catalog(tmp_path,scale='MILHAO',factor_to_brl='1000000',value_original='-20'))
    assert e.quarter(M,'2023-12-31').value == -20000000
    assert svc.rows[0]['value_original_canonical'] == -20
    assert svc.rows[0]['scale'] == 'MILHAO'
    with pytest.raises(ValueError,match='factor'):
        DocumentaryAccounts(catalog(tmp_path,scale='MILHAO',factor_to_brl='1000'))

def test_documentary_result_da_is_separate_from_dva_and_uses_explicit_sign(tmp_path):
    from marketdata.analytics.research_indicators import ResearchIndicators
    p=catalog(tmp_path,scope_details={'matches_ebit_document_and_scope':True,'capitalized_amounts':'excluded'},
              statement_type='NOTE_DRE',account_code='DOC:DA_RESULT',account_name='Income depreciation')
    svc,e,rs=engine(p)
    mapping=dict(variable='doc_da',kind='flow',statements=['NOTE_DRE'],code='DOC:DA_RESULT',names=['Income depreciation'],sign=-1)
    calc=ResearchIndicators(e,{'components':{},'documentary_dda_mapping':mapping})
    result=calc.result_dda('2023-12-31',False)
    assert result.value==20000 and len(result.origins)==1
    assert 'DVA and DFC retained separately' in result.calculation['source_selection']
    # Identical raw numbers without validated result scope are not approved.
    e.rows[-1]['documentary_scope_json']='{}'
    assert calc.result_dda('2023-12-31',False).value is None

def test_documentary_da_does_not_use_absolute_value(tmp_path):
    from marketdata.analytics.research_indicators import ResearchIndicators
    _,e,_=engine(catalog(tmp_path,value_original='20',scope_details={'matches_ebit_document_and_scope':True}))
    calc=ResearchIndicators(e,{'components':{},'documentary_dda_mapping':M|{'sign':-1}})
    assert calc.result_dda('2023-12-31',False).value is None


@pytest.mark.parametrize('delta,documented,available,expected',[(1000,True,'2024-03-01',10000), (2000,True,'2024-03-01',None), (1000,False,'2024-03-01',None), (1000,True,'2024-04-01',None)])
def test_structured_and_annex_candidates_require_bounded_known_precision(tmp_path,delta,documented,available,expected):
    svc,e,rs=engine(catalog(tmp_path,value_original=str((10000+delta)//1000)))
    rs.append(row('2023-12-31','2023-10-01',10000,'2024-03-01',document_key='C|DFP|2023-12-31|1|42',canonical_id='structured'))
    proof=dict(rounding='nearest',quantum_brl=1000,source_sha256='a',source_url='https://official.example',available_date=available)
    precision={r['canonical_id']:proof for r in rs} if documented else {}
    e=KnowledgeQuarters(rs,docs(rs),docs(rs)[0],precision_evidence=precision)
    c=e.quarter(M,'2023-12-31')
    assert c.value==expected
    if expected is not None:
        assert c.origins=={'structured'}
        assert c.calculation['reported_candidate_reconciliation']['no_average_or_value_correction']
        assert svc.rows[0]['value_original_canonical']==11
    else: assert 'contemporaneous_candidates_disagree' in c.reasons


def test_corroborated_annex_does_not_destroy_structured_document_bridge(tmp_path):
    from marketdata.analytics.accounting_basis import AccountingBasis
    svc,_,rs=engine(catalog(tmp_path,value_original='11'))
    structured=row('2023-12-31','2023-10-01',10000,'2024-03-01',document_key='C|DFP|2023-12-31|1|42',canonical_id='csv')
    # Independent later document repeats this exact period, not another quarter.
    bridge=row('2023-12-31','2023-10-01',10000,'2024-05-01',ref='2024-03-31',canonical_id='bridge')
    rows=rs+[structured,bridge]
    proof=dict(rounding='nearest',quantum_brl=1000,source_sha256='a',source_url='https://official.example',available_date='2024-03-01')
    basis=AccountingBasis(rows,M,Decimal('.01'),{r['canonical_id']:proof for r in rows},'2024-05-01')
    reasons,evidence=basis.check({'csv','bridge'})
    assert not reasons and evidence['status']=='reconciled_period_bridges'
    assert evidence['reported_candidate_reconciliations']
    # Uncorroborated source difference remains a conflict, not a valid bridge.
    reasons,_=AccountingBasis(rows,M,Decimal('.01'),{},'2024-05-01').check({'csv','bridge'})
    assert reasons


@pytest.mark.parametrize('known,expected',[(True,-10),(False,None)])
@pytest.mark.parametrize('normalization',[None,'nfc_lower_whitespace_v1','nfd_lower_accent_whitespace_v2'])
def test_validated_description_alias_preserves_concept_not_other_accounts(known,expected,normalization):
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    a=row('2023-03-31','2023-01-01',20,'2023-05-01')
    b=row('2023-06-30','2023-01-01',10,'2023-08-01',account_name='Synonymous defined total')
    mapping=M|{'names':['Defined total','Synonymous defined total'],'description_equivalence':dict(id='eq1',status='validated',
        canonical_description='Defined total',aliases=['Synonymous defined total'],source_sha256='hash',source_url='https://official.example',available_date='2023-08-01' if known else '2023-09-01')}
    if normalization:
        mapping['description_normalization']=normalization
        b['account_name']='  SYNONYMOUS  defined total '
    policy=ComparabilityPolicy(dict(schema_version=1,id='B',version='test',mode='continuity_hypothesis',conflict_search='local_structured_and_scoped_catalog',notes_review='only_explicit_catalog_scopes'))
    c=KnowledgeQuarters([a,b],docs([a,b]),docs([a,b])[-1],comparability_policy=policy).quarter(mapping,'2023-06-30')
    assert c.value==expected
    assert b['account_name']==('  SYNONYMOUS  defined total ' if normalization else 'Synonymous defined total')
    wrong=b|{'account_name':'Profit before tax, a different concept'}
    assert KnowledgeQuarters([a,wrong],docs([a,wrong]),docs([a,wrong])[-1],comparability_policy=policy).quarter(mapping,'2023-06-30').value is None


def test_identity_does_not_depend_on_where_the_source_sits(tmp_path):
    # achado 8 da auditoria de 08/12/2026 e M4 da revisão do PR 88: o caminho local da fonte não entra no digest nem na linhagem
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(); b.mkdir()
    sa, sb = DocumentaryAccounts(catalog(a)), DocumentaryAccounts(catalog(b))
    assert sa.digest == sb.digest
    assert sa.rows[0]['canonical_id'] != sb.rows[0]['canonical_id']  # o id canônico ainda leva o caminho: migração pendente
    assert sa.rows[0]['documentary_source_json'] == sb.rows[0]['documentary_source_json']
    assert 'local_file' not in json.loads(sa.rows[0]['documentary_source_json'])
    assert sa.source_paths != sb.source_paths  # o arquivo continua conferido pelo sha256 onde ele está
    assert DocumentaryAccounts(catalog(a, value_original='-21')).digest != sa.digest
