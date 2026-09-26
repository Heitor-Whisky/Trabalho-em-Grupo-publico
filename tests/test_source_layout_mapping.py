from tests.test_knowledge_quarters import row, docs, M
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.advanced_indicators import AdvancedIndicators
import pytest


def setup(value=10, **change):
    a=row('2023-03-31',None,value,'2023-05-01',account_code='2.07',account_name='Equity',statement_type='BPP')
    d=docs([a])[0]
    variant=dict(id='external-rule',version='1',company_id=a['company_id'],document_key=a['document_key'],consolidated=True,
        start='2022-12-31',end='2023-03-31',statement='BPP',code='2.07',names=['Equity'],
        status='validated',source='official document p3',source_sha256='hash',available_date='2023-05-01')|change
    mapping=M|dict(kind='stock',statements=['BPP'],code='2.03',names=['Equity'],source_variants=[variant],source='external rule')
    wrong=a|dict(canonical_id='provisions',account_code='2.03',account_name='Provisions',analytic_value=0)
    return KnowledgeQuarters([a,wrong],docs([a]),d),mapping


@pytest.mark.parametrize('value',[10,0,-10])
def test_exact_reviewed_layout_not_wrong_same_code(value):
    e,m=setup(value)
    result=e.quarter(m,'2023-03-31')
    assert result.value==value and 'provisions' not in result.origins
    assert result.calculation['semantic_sources'][0]['account_code']=='2.07'
    assert AdvancedIndicators(e,{'components':{'equity':m}}).component('equity','2023-03-31').value==value


@pytest.mark.parametrize('change',[
    {'available_date':'2023-05-02'}, {'status':'pending'}, {'source_sha256':''},
    {'document_key':'other'}, {'consolidated':False}, {'names':['Different concept']},
])
def test_unapproved_or_outside_scope_cannot_release(change):
    e,m=setup(**change)
    assert e.quarter(m,'2023-03-31').value is None


def test_competing_layout_rules_are_conflict():
    e,m=setup();m['source_variants']*=2
    assert 'conflicting_source_layout_mappings' in e.quarter(m,'2023-03-31').reasons


def test_source_restriction_remains_and_base_mapping_unchanged():
    e,m=setup();e.rows[0]['quality_status']='confirmed_conflict'
    assert e.quarter(m,'2023-03-31').value is None


def test_layout_source_hash_required_before_service_cache(tmp_path):
    import hashlib
    from marketdata.services.quarterly_research import mapping_source_paths
    p=tmp_path/'evidence.txt';p.write_text('official preserved evidence')
    _,m=setup();m['source_variants'][0].update(source=str(p),source_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    assert mapping_source_paths({'accounts':[m]})==[p]
    p.write_text('changed')
    with pytest.raises(ValueError,match='hash mismatch'):
        mapping_source_paths({'accounts':[m]})
    e,m=setup();m.pop('source_variants')
    assert e.quarter(m,'2023-03-31').value is None
