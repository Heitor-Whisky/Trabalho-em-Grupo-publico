import json
import polars as pl
import pytest
from marketdata.services.analytical_contract import apply_contract, validate_contract


def frame(values):
    return pl.DataFrame([dict(company_id='C',reference_date='2023-12-31',knowledge_date='2024-03-01',
        observation_document='D1',consolidated=True,variable=k,value=v,value_decimal=str(v) if v is not None else None,
        reasons=[],formula='old',status='available',canonical_components=[k],component_documents=['D1'],
        hypothesis_dependent=k=='flow',evidence_class='continuity_hypothesis' if k=='flow' else 'reported',
        hypotheses_json='[]',pending_checks=['notes_not_reviewed'] if k=='flow' else [],calculation_json='{}') for k,v in values.items()],infer_schema_length=None)


def recipe():
    return dict(schema_version=1,version='v1',recipes=[dict(variable='ratio',components=['flow','average'],operation='ratio',formula='flow/average')])


def test_final_stock_is_never_substituted_for_missing_average():
    f=frame(dict(flow=20.,ending=100.,average=None,ratio=.2))
    out,_=apply_contract(f,recipe());r=out.filter(pl.col('variable')=='ratio').row(0,named=True)
    assert r['value'] is None and 'missing_or_restricted_component' in r['reasons']
    assert f.filter(pl.col('variable')=='ratio')['value'][0]==.2


def test_existing_ratio_recalculated_and_dependencies_follow_selected_operands():
    out,_=apply_contract(frame(dict(flow=-20.,ending=100.,average=80.,ratio=-.2)),recipe())
    r=out.filter(pl.col('variable')=='ratio').row(0,named=True)
    assert r['value']==-.25 and r['hypothesis_dependent']
    assert r['canonical_components']==['average','flow']
    assert 'notes_not_reviewed' in r['pending_checks']
    assert json.loads(r['calculation_json'])['superseded_recipe']['value']==-.2


@pytest.mark.parametrize('field,value',[('knowledge_date','2025-01-01'),('consolidated',False),('observation_document','D2')])
def test_context_mismatch_rejected(field,value):
    f=frame(dict(flow=20.,average=80.,ratio=.2)).with_columns(pl.when(pl.col('variable')=='flow').then(pl.lit(value)).otherwise(pl.col(field)).alias(field))
    with pytest.raises(ValueError,match='context mismatch'):apply_contract(f,recipe())


def test_zero_and_restrictions_propagate_and_alias_uses_only_declared_variant():
    f=frame(dict(flow=0.,average=80.,ratio=.2,identified=2.,leases=4.,generic=4.))
    c=recipe();c['recipes'].append(dict(variable='generic',components=['identified'],operation='alias',formula='identified_alias'))
    out,_=apply_contract(f,c)
    assert out.filter(pl.col('variable')=='ratio')['value'][0]==0
    assert out.filter(pl.col('variable')=='generic')['value'][0]==2
    f=f.with_columns(pl.when(pl.col('variable')=='flow').then(pl.lit(['source_conflict'])).otherwise(pl.col('reasons')).alias('reasons'))
    out,_=apply_contract(f,c)
    assert out.filter(pl.col('variable')=='ratio')['value'][0] is None


def test_inconsistent_ebitda_fails_instead_of_repairing_components():
    f=frame(dict(ebit=10.,dda=3.,ebitda=18.))
    c=dict(identities=[dict(variable='ebitda',components=['ebit','dda'])])
    with pytest.raises(ValueError,match='identity violated'):validate_contract(f,c)


def test_completeness_identity_rejects_missing_output_with_all_components():
    f=frame(dict(ebit=10.,dda=3.,ebitda=None))
    c=dict(identities=[dict(variable='ebitda',components=['ebit','dda'],require_available=True)])
    with pytest.raises(ValueError,match='identity violated'):validate_contract(f,c)


def test_idempotent_values_and_no_duplicate_rows():
    f=frame(dict(flow=20.,average=80.,ratio=.2))
    a,_=apply_contract(f,recipe());b,_=apply_contract(a,recipe())
    assert a.select('variable','value').equals(b.select('variable','value'))
    assert not b.select('company_id','reference_date','variable').is_duplicated().any()


@pytest.mark.parametrize('prior,expected',[(60.,80.),(None,None),(0.,50.),(-140.,-20.)])
def test_mean_uses_exported_endpoints_and_propagates_missing_prior(prior,expected):
    c=recipe();c['recipes'].insert(0,dict(variable='average',components=['ending','prior'],operation='mean',formula='(ending+prior)/2'))
    out,_=apply_contract(frame(dict(flow=20.,ending=100.,prior=prior,average=80.,ratio=.25)),c)
    assert out.filter(pl.col('variable')=='average')['value'][0]==expected
    ratio=out.filter(pl.col('variable')=='ratio').row(0,named=True)
    assert ratio['value']==(20/expected if expected is not None and expected>0 else None)
    assert json.loads(out.filter(pl.col('variable')=='average')['calculation_json'][0])['operation']=='mean'


@pytest.mark.parametrize('prior',[0.,-140.])
def test_external_positive_endpoint_policy_is_not_relaxed_by_integration(prior):
    c=recipe();c['recipes'].insert(0,dict(variable='average',components=['ending','prior'],operation='mean',positive_components=True,formula='(ending+prior)/2'))
    out,_=apply_contract(frame(dict(flow=20.,ending=100.,prior=prior,average=None,ratio=None)),c)
    for variable in ['average','ratio']:
        r=out.filter(pl.col('variable')==variable).row(0,named=True)
        assert r['value'] is None and 'nonpositive_component' in r['reasons']
