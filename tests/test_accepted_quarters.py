import json
from copy import deepcopy
import polars as pl
import pytest
from marketdata.services.analytical_contract import apply_contract


def fixture():
    rows=[]
    for d,k,v in [('2022-12-31','2023-03-01',-10),('2023-03-31','2023-05-01',0),
                  ('2023-06-30','2023-08-01',30),('2023-09-30','2023-11-01',40)]:
        for variable,value in [('flow_quarter',v),('flow_ttm',None),('revenue_ttm',100),('margin',None)]:
            rows.append(dict(company_id='C',reference_date=d,knowledge_date=k,observation_document=d,
                consolidated=True,unit='BRL',comparability_policy_sha256='B1',variable=variable,
                value=value,value_decimal=str(value) if value is not None else None,
                reasons=[] if value is not None else ['missing_or_restricted_component'],
                formula='old',canonical_components=[d],component_documents=[d],hypothesis_dependent=False,
                hypotheses_json='[]',pending_checks=[],calculation_json='{}',evidence_class='reported'))
    contract={'schema_version':1,'version':'test','accepted_quarters':{
        'schema_version':1,'version':'accepted-v1','mode':'accepted_observation_quarters',
        'flows':[{'quarter':'flow_quarter','ttm':'flow_ttm','kind':'additive_flow'}]},
        'recipes':[{'variable':'margin','components':['flow_ttm','revenue_ttm'],
                    'operation':'ratio','formula':'flow/revenue'}]}
    return rows,contract


def last(out,variable='flow_ttm'):
    return out.filter((pl.col('reference_date')=='2023-09-30')&(pl.col('variable')==variable)).row(0,named=True)


def test_accepted_vintages_recover_sum_and_dependent_preserve_negative_zero():
    rows,c=fixture();out,changes=apply_contract(pl.DataFrame(rows),c)
    r=last(out);assert r['value']==60 and r['hypothesis_dependent']
    assert last(out,'margin')['value']==.6 and last(out,'margin')['hypothesis_dependent']
    assert json.loads(r['calculation_json'])['accepted_quarters_candidate']['decision']=='selected'
    again,_=apply_contract(out,c)
    assert again.select('variable','value').equals(out.select('variable','value'))


@pytest.mark.parametrize('fault',['missing','future','scope','unit','policy','quality','conflict','operand_revision','metadata'])
def test_guards_preserved(fault):
    rows,c=fixture();p=rows[0];target=rows[-3]
    if fault=='missing':rows=rows[4:]
    elif fault=='future':p['knowledge_date']='2024-01-01'
    elif fault=='scope':p['consolidated']=False
    elif fault=='unit':p['unit']='USD'
    elif fault=='policy':p['comparability_policy_sha256']='A'
    elif fault=='quality':p['reasons']=['value_conflict']
    elif fault=='conflict':target['reasons']=['incompatible_comparative_accounting_basis']
    elif fault=='operand_revision':target['calculation_json']=json.dumps({'continuity_not_applied':'operand_period_restated'})
    else:p['component_documents']=[]
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value'] is None


def test_valid_annual_keeps_priority_and_alternative_difference_visible():
    rows,c=fixture();rows[-3].update(value=65,value_decimal='65',reasons=[])
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==65 and not r['hypothesis_dependent']
    assert 'accepted_vintages_alternative_differs_from_selected_TTM' in r['calculation_warnings']
    assert json.loads(r['calculation_json'])['accepted_quarters_candidate']['difference_from_selected']=='-5'


@pytest.mark.parametrize('old_route_problem',['scope','conflict','operand_revision'])
def test_complete_series_uses_accepted_values_not_rejected_reconstruction(old_route_problem):
    rows,c=fixture();c['accepted_quarters']['mode']='accepted_series_complete'
    if old_route_problem=='scope':rows[0]['consolidated']=False
    if old_route_problem=='conflict':rows[-3]['reasons']=['valid_ttm_routes_disagree']
    if old_route_problem=='operand_revision':rows[-3]['calculation_json']=json.dumps({'continuity_not_applied':'operand_period_restated'})
    out,_=apply_contract(pl.DataFrame(rows),c)
    assert last(out)['value']==60
    assert last(out,'margin')['value']==.6
    assert last(out)['calculation_warnings']
    assert last(out)['result_known_at_observation_cutoff']


def test_complete_series_records_future_availability_instead_of_claiming_asof():
    rows,c=fixture();c['accepted_quarters']['mode']='accepted_series_complete'
    rows[0]['knowledge_date']='2024-02-01'
    out,_=apply_contract(pl.DataFrame(rows),c)
    for var in ['flow_ttm','margin']:
        r=last(out,var)
        assert r['value'] is not None
        assert r['result_available_from']=='2024-02-01'
        assert r['result_known_at_observation_cutoff'] is False
    again,_=apply_contract(out,c)
    assert last(again)['result_available_from']=='2024-02-01'


def test_complete_series_does_not_impute_missing_or_invalid_quarter():
    rows,c=fixture();c['accepted_quarters']['mode']='accepted_series_complete'
    rows[0]['value']=None;rows[0]['value_decimal']=None
    out,_=apply_contract(pl.DataFrame(rows),c)
    assert last(out)['value'] is None


def test_selected_vintages_and_negative_flag_follow_new_value_and_dependents():
    rows,c=fixture()
    for row in rows:
        row['historical_series']='latest_comparable_available_at_observation_cutoff'
        row['negative_value_flag']=False
        if row['variable']=='flow_quarter':
            row.update(value=-10,value_decimal='-10')
    out,_=apply_contract(pl.DataFrame(rows),c)
    for variable in ['flow_ttm','margin']:
        result=last(out,variable)
        assert result['negative_value_flag'] is True
        assert result['historical_series']=='accepted_quarters_at_original_observation_cutoffs'
    assert last(out,'revenue_ttm')['historical_series']=='latest_comparable_available_at_observation_cutoff'


def test_four_rows_are_not_necessarily_four_consecutive_quarters():
    rows,c=fixture()
    for r in rows[:4]:r['reference_date']='2022-09-30'
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value'] is None


def test_weighted_sum_and_tax_dependents():
    rows,c=fixture();c['recipes']=[{'variable':'margin','components':['flow_ttm','revenue_ttm'],
        'operation':'weighted_sum','weights':[1,-1],'formula':'flow-revenue'}]
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out,'margin')['value']==-40


def test_revision_outside_selected_window_is_not_a_revision_of_accepted_operands():
    rows,c=fixture();rows[-3]['calculation_json']=json.dumps({'continuity_not_applied':'operand_period_restated',
        'operand_revisions':[{'period':['2022-01-01','2022-09-30']}]})
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60
    rows[-3]['calculation_json']=json.dumps({'continuity_not_applied':'operand_period_restated',
        'operand_revisions':[{'period':['2023-01-01','2023-03-31']}]})
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value'] is None


def test_missing_ttm_unit_is_obtained_from_selected_normalized_quarters():
    rows,c=fixture();rows[-3]['unit']=None
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['unit']=='BRL' and last(out)['value']==60
