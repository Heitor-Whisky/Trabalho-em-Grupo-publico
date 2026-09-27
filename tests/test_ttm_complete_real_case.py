"""Small frozen regression of the reported RADL gap; no company logic in engine."""
import polars as pl
from marketdata.services.analytical_contract import apply_contract


def test_four_accepted_quarters_cross_scope_reproduce_2016_gap():
    rows=[]
    for day,value,scope in [('2015-09-30',2285168000,False),('2015-12-31',2458254000,True),
                            ('2016-03-31',2515427000,True),('2016-06-30',2783211000,True)]:
        for var,val in [('revenue_quarter',value),('revenue_ttm',None)]:
            rows.append(dict(company_id='fixture_entity',reference_date=day,variable=var,value=val,
                value_decimal=str(val) if val is not None else None,knowledge_date=day,
                consolidated=scope,unit='BRL',comparability_policy_sha256='B',
                canonical_components=[day],component_documents=[day],hypotheses_json='[]',
                calculation_json='{}',reasons=[] if val is not None else ['documentary_restriction']))
    contract={'schema_version':1,'version':'complete-test','accepted_quarters':{
        'schema_version':1,'version':'complete-test','mode':'accepted_series_complete',
        'flows':[{'quarter':'revenue_quarter','ttm':'revenue_ttm','kind':'additive_flow'}]}}
    result,_=apply_contract(pl.DataFrame(rows),contract)
    selected=result.filter((pl.col('reference_date')=='2016-06-30')&(pl.col('variable')=='revenue_ttm')).row(0,named=True)
    assert selected['value']==10042060000
    assert selected['accepted_series_source_scopes']==['False','True']
    assert 'accepted_quarters_dimension_mismatch:consolidated' in selected['calculation_warnings']
