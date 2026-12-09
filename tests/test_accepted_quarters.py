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


def _break_fixture(accumulated=None, quarter='flow_quarter', date='2023-06-30'):
    rows,c=fixture();c['accepted_quarters']['mode']='accepted_series_complete'
    c['accepted_quarters']['presentation_break_guard']={'version':'quebras-test','breaks':[
        {'quarter':quarter,'company_id':'C','consolidated':True,'reference_date':date}]}
    rows[-3]['reasons']=['valid_ttm_routes_disagree']
    if accumulated is not None:
        rows[-3]['calculation_json']=json.dumps({'period_end':'2023-09-30','accumulated_route':accumulated,'quarter_sum_route':{'value':'60','reasons':[]}})
    return rows,c


def test_a_presentation_break_gives_way_to_the_accumulated_route_with_a_mark():
    # step 5a (29/11/2026): the sum would add quarters of two presentations; the engine's annual + YTD - prior YTD takes its place, marked
    rows,c=_break_fixture({'value':'75','reasons':[],'origins':['a','b','c'],'formula':'prior_annual_plus_current_ytd_minus_prior_ytd'})
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==75 and r['formula']=='accumulated_route_across_presentation_break' and r['hypothesis_dependent']
    assert 'accepted_quarters_presentation_break' in r['calculation_warnings']
    assert json.loads(r['calculation_json'])['accepted_quarters_candidate']['decision']=='presentation_break_accumulated_route'
    assert last(out,'margin')['value']==.75


@pytest.mark.parametrize('accumulated',[None,{'value':None,'reasons':['missing_or_restricted_component']},{'value':'75','reasons':['accounting_basis_context_insufficient']}])
def test_a_presentation_break_without_a_clean_accumulated_route_leaves_the_ttm_empty_with_its_cause(accumulated):
    rows,c=_break_fixture(accumulated if accumulated is not None else None)
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value'] is None and 'accepted_quarters_presentation_break' in r['reasons']
    assert last(out,'margin')['value'] is None


def test_a_presentation_break_outside_the_window_or_on_another_scope_changes_nothing():
    for date in ['2022-09-30']:
        rows,c=_break_fixture(date=date)
        out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60
    rows,c=_break_fixture();c['accepted_quarters']['presentation_break_guard']['breaks'][0]['consolidated']=False
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60


def test_a_presentation_break_on_an_undeclared_flow_is_refused():
    rows,c=_break_fixture(quarter='other_quarter')
    with pytest.raises(ValueError,match='presentation_break_guard'):
        apply_contract(pl.DataFrame(rows),c)


def test_the_reintegration_finds_the_accumulated_route_under_the_integration_wrapper():
    # review of 30/11/2026: the integration contract runs first, in its own mode, and wraps the cell's calculation; the reintegration must still read the route
    rows,c=_break_fixture({'value':'75','reasons':[],'origins':['a'],'formula':'prior_annual_plus_current_ytd_minus_prior_ytd'})
    first=deepcopy(c);first['accepted_quarters']['mode']='accepted_observation_quarters'
    out,_=apply_contract(pl.DataFrame(rows),first)
    assert last(out)['value'] is None and 'accepted_quarters_presentation_break' in last(out)['reasons']
    again,_=apply_contract(out,c);r=last(again)
    assert r['value']==75 and r['formula']=='accumulated_route_across_presentation_break'
    assert r['result_available_from']=='2023-11-01' and r['result_known_at_observation_cutoff']


def _trail_shape(value, end='2023-09-30'):
    # the shape of the vivo_bloco7_1 trail (simulation of 30/11/2026): the TTM selection sits under original_route.inputs[0]
    selection={'period_start':'2022-10-01','period_end':end,'reported_route':{'value':None,'reasons':['x']},
               'quarter_sum_route':{'value':'60','reasons':[]},
               'accumulated_route':{'value':value,'reasons':[],'origins':['a'],'formula':'prior_annual_plus_current_ytd_minus_prior_ytd',
                                    'calculation':{'inputs':[{'period_end':'2022-12-31','accumulated_route':{'value':'999','reasons':[]}}]}}}
    return {'method':'accepted_quarters_route_selection','original_route':{'method':'scope_selection','inputs':[selection]}}


def test_the_accumulated_route_is_found_where_the_trail_keeps_it_and_not_in_an_operand():
    rows,c=_break_fixture();rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==75


def test_a_negative_accumulated_revenue_is_not_taken():
    rows,c=_break_fixture();rows[-3]['calculation_json']=json.dumps(_trail_shape('-10.9'))
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value'] is None and 'accepted_quarters_presentation_break_negative_accumulated_route' in r['reasons']


@pytest.mark.parametrize('action, value, cause',[('keep_sum',60,'accepted_quarters_presentation_break_sum_proven_by_documents'),
                                                 ('empty',None,'accepted_quarters_presentation_break_route_contradicted_by_documents')])
def test_a_ttm_a_person_decided_from_the_documents_follows_that_decision(action, value, cause):
    rows,c=_break_fixture();rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    c['accepted_quarters']['presentation_break_guard']['overrides']=[{'company_id':'C','consolidated':True,'reference_date':'2023-09-30','action':action,'proof':'p'}]
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==value
    assert cause in (r.get('calculation_warnings') or []) + (r['reasons'] or [])


def test_an_override_without_its_proof_is_refused():
    rows,c=_break_fixture()
    c['accepted_quarters']['presentation_break_guard']['overrides']=[{'company_id':'C','consolidated':True,'reference_date':'2023-09-30','action':'keep_sum'}]
    with pytest.raises(ValueError,match='overrides'):
        apply_contract(pl.DataFrame(rows),c)


def _proven(**change):
    return {'company_id':'C','consolidated':True,'reference_date':'2023-09-30','action':'proven_value','proof':'p','value':'71.5',
            'documents':['d9'],'accounts':['3.01'],'known_at':'2023-10-20'} | change


def test_a_value_a_person_proved_from_the_documents_replaces_both_routes():
    rows,c=_break_fixture();rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    c['accepted_quarters']['presentation_break_guard']['overrides']=[_proven()]
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==71.5 and r['formula']=='documented_value_across_presentation_break' and not r['hypothesis_dependent']
    assert list(r['component_documents'])==['d9'] and r['result_available_from']=='2023-11-01'
    assert {'accepted_quarters_presentation_break','accepted_quarters_presentation_break_value_proven_by_documents'} <= set(r['calculation_warnings'])
    assert json.loads(r['calculation_json'])['accepted_quarters_candidate']['decision']=='presentation_break_proven_value'


def test_a_value_proved_by_a_document_filed_after_the_cutoff_is_not_taken():
    rows,c=_break_fixture();rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    c['accepted_quarters']['presentation_break_guard']['overrides']=[_proven(known_at='2023-11-02')]
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value'] is None and 'accepted_quarters_presentation_break_proof_filed_after_cutoff' in r['reasons']


@pytest.mark.parametrize('change',[{'value':'x'},{'documents':[]},{'accounts':[]},{'known_at':None}])
def test_a_proven_value_without_its_value_documents_or_date_is_refused(change):
    rows,c=_break_fixture()
    c['accepted_quarters']['presentation_break_guard']['overrides']=[_proven(**change)]
    with pytest.raises(ValueError,match='overrides'):
        apply_contract(pl.DataFrame(rows),c)


def test_a_cell_a_person_read_is_decided_even_where_the_rule_sees_no_break():
    # Hapvida 31/03/2024 and 30/06/2024 (30/11/2026): the change of presentation in 1T24 is not seen by comparing a quarter alone
    rows,c=_break_fixture(date='2022-09-30');rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    c['accepted_quarters']['presentation_break_guard']['overrides']=[_proven()]
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==71.5 and r['formula']=='documented_value_across_presentation_break'


def test_an_override_without_a_break_touches_only_the_revenue_quarters():
    rows,c=_break_fixture(date='2022-09-30');rows[-3]['calculation_json']=json.dumps(_trail_shape('75'))
    g=c['accepted_quarters']['presentation_break_guard'];g['overrides']=[_proven()];g['quarters']=['other_quarter']
    with pytest.raises(ValueError,match='quarters'):
        apply_contract(pl.DataFrame(rows),c)
    g['quarters']=[]
    g['breaks']=[]
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60


def _conflict_fixture(mode='accepted_series_complete', accumulated='75', comparison='conflict', rule=True):
    # the engine left the TTM empty because its accumulated route (75) and its quarter sum (60) disagree
    rows,c=fixture();c['accepted_quarters']['mode']=mode
    if rule:
        c['accepted_quarters']['route_conflict_accumulated']={'version':'conflito-teste'}
    rows[-3]['reasons']=['valid_ttm_routes_disagree']
    rows[-3]['calculation_json']=json.dumps({'period_end':'2023-09-30','comparison':comparison,'reported_route':{'value':None,'reasons':['x']},
        'quarter_sum_route':{'value':'60','reasons':[]},'accumulated_route':{'value':accumulated,'reasons':[],'origins':['a','b']}})
    return rows,c


@pytest.mark.parametrize('mode',['accepted_series_complete','accepted_observation_quarters'])
def test_routes_that_disagree_take_the_accumulated_route_with_a_mark(mode):
    # the researcher's rule of 08/12/2026: the sum of the accepted quarters no longer fills a cell the engine found in conflict
    out,_=apply_contract(pl.DataFrame(_conflict_fixture(mode)[0]),_conflict_fixture(mode)[1]);r=last(out)
    assert r['value']==75 and r['formula']=='accumulated_route_preferred_over_disagreeing_quarter_sum' and r['canonical_components']==['a','b']
    assert 'accumulated_route_preferred_over_disagreeing_quarter_sum' in r['calculation_warnings'] and r['hypothesis_dependent']
    assert json.loads(r['hypotheses_json'])[-1]['quarter_sum_value']=='60'
    assert json.loads(r['calculation_json'])['accepted_quarters_candidate']['decision']=='route_conflict_accumulated_route'
    assert last(out,'margin')['value']==.75


def test_without_the_rule_a_conflict_or_an_invalid_accumulated_route_keeps_the_earlier_behavior():
    rows,c=_conflict_fixture(rule=False)
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60  # the sum, as in v17
    rows,c=_conflict_fixture(mode='accepted_observation_quarters',rule=False)
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value'] is None
    rows,c=_conflict_fixture(accumulated=None)
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60
    rows,c=_conflict_fixture(comparison='no_valid_route')
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==60


SUPERSEDED = 'accepted_quarter_document_superseded_before_final_cutoff'


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_quarter_read_from_a_document_superseded_by_the_cutoff_blocks_the_sum_in_both_modes(mode):
    # 014346 in 2024-09 (09/12/2026): the sum took the fourth quarter of a first version replaced eight days later, seven months before the cutoff
    rows, c = fixture()
    c['accepted_quarters']['mode'] = mode
    c['accepted_quarters']['superseded_version_guard'] = {'version': 'g', 'superseded': {'2022-12-31': '2023-03-09'}}
    out, changes = apply_contract(pl.DataFrame(rows), c)
    r = last(out)
    assert r['value'] is None and SUPERSEDED in r['reasons'] and last(out, 'margin')['value'] is None
    candidate = json.loads(r['calculation_json'])['accepted_quarters_candidate']
    assert candidate['decision'] == 'candidate_restricted' and SUPERSEDED in candidate['blockers']
    assert candidate['superseded_documents'] == {'2022-12-31': '2023-03-09'} and candidate['superseded_version_guard'] == 'g'
    # a version filed after the cutoff of the line (2023-11-01) was not known at it, and a document outside the sum does not count
    c['accepted_quarters']['superseded_version_guard']['superseded'] = {'2022-12-31': '2023-11-02', '2022-09-30': '2023-01-01'}
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 60
    c['accepted_quarters']['superseded_version_guard']['superseded'] = {'2023-06-30': '2023-11-01'}  # filed on the cutoff day: known at it
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] is None


def test_the_superseded_guard_does_not_touch_a_line_with_a_valid_route_and_a_malformed_one_is_refused():
    rows, c = fixture()
    rows[-3].update(value=65, value_decimal='65', reasons=[])
    c['accepted_quarters']['superseded_version_guard'] = {'version': 'g', 'superseded': {'2022-12-31': '2023-03-09'}}
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 65 and SUPERSEDED not in (last(out)['reasons'] or [])
    for bad in ({'superseded': {}}, {'version': 'g'}, {'version': 'g', 'superseded': {'d': '2023'}}, {'version': 'g', 'superseded': ['d']}):
        rows, c = fixture()
        c['accepted_quarters']['superseded_version_guard'] = bad
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)


CONTRADICTED = 'accumulated_route_year_to_date_contradicted_by_own_document'
ACCUMULATED = 'prior_annual_plus_current_ytd_minus_prior_ytd'


QUARTER_CONTRADICTED = 'quarter_sum_reads_row_contradicted_by_own_document'
CONFIRMED = 'accumulated_route_where_quarter_sums_read_contradicted_row'
QUARTER_SUM = 'sum_four_consecutive_quarters_at_current_cutoff'
ENTRY = {'case': 'sinal_trocado', 'document_key': 'D', 'quarter_alone': 'alone', 'verdicts': [['2023-10-01', 'accumulated_wrong', 'N']]}
EVIDENCE = {'year_to_date': 'ytd', 'case': 'sinal_trocado', 'document_key': 'D', 'state': 'accumulated_wrong', 'next_document': 'N'}


def _contradicted_fixture(mode='accepted_series_complete', value=75, origins=('a', 'ytd'), selected=ACCUMULATED, reasons=(), **entry):
    # the engine took (or compared) its accumulated route, which reads the year-to-date row 'ytd' that its own ITR contradicts; by default the
    # next ITR, filed before the cell's cutoff (2023-11-01), showed that the wrong row is the year to date
    rows, c = fixture(); c['accepted_quarters']['mode'] = mode
    c['accepted_quarters']['accumulated_contradiction_guard'] = {'version': 'acumulado-teste', 'contradicted': {'ytd': ENTRY | entry}}
    rows[-3].update(value=value, value_decimal=str(value) if value is not None else None, reasons=list(reasons), formula=selected)
    rows[-3]['calculation_json'] = json.dumps({'period_end': '2023-09-30', 'selected_route': selected, 'comparison': 'single_valid_route' if value is not None else 'conflict',
        'reported_route': {'value': None, 'reasons': ['x']}, 'quarter_sum_route': {'value': '60' if value is None else None, 'reasons': [] if value is None else ['missing_or_restricted_component']},
        'accumulated_route': {'value': '75', 'reasons': [], 'origins': list(origins), 'formula': ACCUMULATED}})
    return rows, c


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_contradicted_year_to_date_withdraws_the_accumulated_route_and_the_sum_stands(mode):
    # 004448 in 2025-06 (09/12/2026): the six months of the ITR with the sign flipped; the researcher's rule: the route is out, the sum stands
    rows, c = _contradicted_fixture(mode)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and r['formula'] == 'sum_four_accepted_observation_quarters' and CONTRADICTED in r['calculation_warnings']
    calculation = json.loads(r['calculation_json'])
    route = calculation['original_route']['accumulated_route']
    assert CONTRADICTED in route['reasons'] and route['withdrawn_value'] == '75' and route['accumulated_contradiction_guard'] == 'acumulado-teste'
    assert route['contradicted_rows'] == {'ytd': EVIDENCE}
    assert calculation['accepted_quarters_candidate']['decision'] == 'selected' and last(out, 'margin')['value'] == .6
    from marketdata.services import profit_identity
    assert 'A' not in profit_identity.candidates(r, '2023-09-30')  # no later rule takes the route back


def test_a_contradicted_year_to_date_without_the_sum_leaves_the_cell_empty_with_its_cause():
    rows, c = _contradicted_fixture()
    rows[4].update(value=None, value_decimal=None, reasons=['missing_or_restricted_component'])  # a quarter of the sum is missing
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [CONTRADICTED] and last(out, 'margin')['value'] is None
    assert any(x['variable'] == 'flow_ttm' and x['previous_value'] == 75 and x['value'] is None for x in changes.to_dicts())
    from marketdata.services.gap_diagnostics import REASON_CAUSE
    assert REASON_CAUSE[CONTRADICTED] == 'route_disagreement'


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_conflict_with_a_contradicted_year_to_date_is_not_a_conflict_and_the_conflict_rule_does_not_take_it(mode):
    rows, c = _contradicted_fixture(mode, value=None, selected='sum_four_consecutive_quarters_at_current_cutoff', reasons=['valid_ttm_routes_disagree'])
    c['accepted_quarters']['route_conflict_accumulated'] = {'version': 'conflito-teste'}
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and r['formula'] == 'sum_four_accepted_observation_quarters' and CONTRADICTED in r['calculation_warnings']
    # a presentation break does not take the contradicted route either
    c['accepted_quarters']['presentation_break_guard'] = {'version': 'q', 'breaks': [{'quarter': 'flow_quarter', 'company_id': 'C', 'consolidated': True, 'reference_date': '2023-06-30'}]}
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and CONTRADICTED in r['reasons'] and 'accepted_quarters_presentation_break' in r['reasons']


def test_the_guard_touches_only_the_route_that_reads_the_contradicted_row_and_a_malformed_one_is_refused():
    rows, c = _contradicted_fixture(origins=('a', 'b'))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and CONTRADICTED not in (r['calculation_warnings'] or [])
    rows, c = _contradicted_fixture(selected='sum_four_consecutive_quarters_at_current_cutoff')  # the value is the engine's sum: it stays, the route is marked
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and CONTRADICTED in json.loads(r['calculation_json'])['original_route']['accumulated_route']['reasons']
    for bad in ({'contradicted': {}}, {'version': 'g'}, {'version': 'g', 'contradicted': {'x': 'sinal'}}, {'version': 'g', 'contradicted': {'x': {'case': 'c'}}},
                {'version': 'g', 'contradicted': {'x': {'case': 'c', 'document_key': 'D'}}},  # the guard before the tie-break: prepare again
                {'version': 'g', 'contradicted': {'x': ENTRY | {'verdicts': [['2023-10-01', 'talvez', 'N']]}}},
                {'version': 'g', 'contradicted': {'x': ENTRY | {'verdicts': [['2023-10', 'inconclusive', 'N']]}}}):
        rows, c = _contradicted_fixture()
        c['accepted_quarters']['accumulated_contradiction_guard'] = bad
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)


def _quarter_route(rows, value='60', origins=('alone', 'b')):
    calculation = json.loads(rows[-3]['calculation_json'])
    calculation['quarter_sum_route'] = {'value': value, 'reasons': [], 'origins': list(origins), 'formula': QUARTER_SUM}
    rows[-3]['calculation_json'] = json.dumps(calculation)


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
@pytest.mark.parametrize('verdicts', [[], [['2023-11-02', 'accumulated_wrong', 'N']], [['2023-10-01', 'inconclusive', 'N']],
                                      [['2023-09-15', 'accumulated_wrong', 'N'], ['2023-10-20', 'inconclusive', 'N2']]])
def test_until_the_next_itr_decides_neither_the_year_to_date_nor_the_quarter_alone_is_read(mode, verdicts):
    # researcher's second decision of 09/12/2026: the contradiction does not say which row is wrong (008893 in the second quarter of 2023: the
    # quarter alone). Without the next ITR at the cutoff, filed after it, or inconclusive (the last version filed decides), the cell is empty
    rows, c = _contradicted_fixture(mode, quarter_alone='2023-06-30', verdicts=verdicts)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [CONTRADICTED, QUARTER_CONTRADICTED] and last(out, 'margin')['value'] is None
    assert any(x['variable'] == 'flow_ttm' and x['previous_value'] == 75 and x['value'] is None for x in changes.to_dicts())
    calculation = json.loads(r['calculation_json'])
    candidate = calculation['accepted_quarters_candidate']
    assert candidate['decision'] == 'candidate_restricted' and QUARTER_CONTRADICTED in candidate['blockers']
    state = 'inconclusive' if verdicts and verdicts[-1][0] <= '2023-11-01' else 'undecided'
    assert candidate['contradicted_rows']['2023-06-30']['state'] == state == calculation['original_route']['accumulated_route']['contradicted_rows']['ytd']['state']
    from marketdata.services import profit_identity
    from marketdata.services.gap_diagnostics import REASON_CAUSE
    assert profit_identity.candidates(r, '2023-09-30') == {} and REASON_CAUSE[QUARTER_CONTRADICTED] == 'route_disagreement'
    # the engine's own sum of the four quarters reads the quarter alone too: its value is withdrawn
    rows, c = _contradicted_fixture(mode, value=60, selected=QUARTER_SUM, quarter_alone='2023-06-30', verdicts=verdicts)
    _quarter_route(rows, origins=('2023-06-30', 'b'))
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [CONTRADICTED, QUARTER_CONTRADICTED]
    assert json.loads(r['calculation_json'])['original_route']['quarter_sum_route']['withdrawn_value'] == '60'


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_year_to_date_the_next_itr_confirms_is_read_and_the_sums_with_the_quarter_alone_are_not(mode):
    verdicts = [['2023-10-01', 'quarter_alone_wrong', 'N']]
    # the engine had the two routes in conflict: the confirmed year to date gives the cell, marked, and the sums are barred
    rows, c = _contradicted_fixture(mode, value=None, selected=QUARTER_SUM, reasons=['valid_ttm_routes_disagree'], quarter_alone='2023-06-30', verdicts=verdicts)
    _quarter_route(rows, origins=('2023-06-30', 'b'))
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == CONFIRMED and r['canonical_components'] == ['a', 'ytd'] and r['hypothesis_dependent']
    assert CONFIRMED in r['calculation_warnings'] and QUARTER_CONTRADICTED in r['calculation_warnings'] and last(out, 'margin')['value'] == .75
    calculation = json.loads(r['calculation_json'])
    assert calculation['accepted_quarters_candidate']['decision'] == 'accumulated_route_quarter_sums_contradicted'
    route = calculation['original_route']
    assert route['accumulated_route']['reasons'] == [] and route['accumulated_route']['confirmed_year_to_date']['ytd']['next_document'] == 'N'
    assert route['quarter_sum_route']['reasons'] == [QUARTER_CONTRADICTED]
    from marketdata.services import profit_identity
    assert set(profit_identity.candidates(r, '2023-09-30')) == {'A'} and profit_identity.current_route(r, '2023-09-30') == 'A'
    # the value was the engine's sum of the quarters: withdrawn, and the confirmed year to date takes the cell
    rows, c = _contradicted_fixture(mode, value=60, selected=QUARTER_SUM, quarter_alone='2023-06-30', verdicts=verdicts)
    _quarter_route(rows, origins=('2023-06-30', 'b'))
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == CONFIRMED
    assert [(x['previous_value'], x['value']) for x in changes.to_dicts() if x['variable'] == 'flow_ttm'] == [(60, None), (None, 75)]
    # the value already was the accumulated route: it stays, and the route is not marked
    rows, c = _contradicted_fixture(mode, quarter_alone='2023-06-30', verdicts=verdicts)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and CONTRADICTED not in (r['calculation_warnings'] or [])
    # another hard restriction of the cell is not bypassed
    rows, c = _contradicted_fixture(mode, value=None, selected=QUARTER_SUM, reasons=['valid_ttm_routes_disagree', 'scoped_documentary_issue'],
                                    quarter_alone='2023-06-30', verdicts=verdicts)
    _quarter_route(rows, origins=('2023-06-30', 'b'))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and QUARTER_CONTRADICTED in r['reasons']


def test_a_later_cell_that_only_reads_the_quarter_alone_follows_the_same_verdict():
    # the cell one quarter later: its accumulated route reads other rows, its sums still hold the quarter of the contradicted ITR
    for verdict, value in (('accumulated_wrong', 60), ('quarter_alone_wrong', None), ('inconclusive', None)):
        rows, c = _contradicted_fixture(value=None, origins=('a', 'b'), selected=QUARTER_SUM, quarter_alone='2023-06-30', verdicts=[['2023-10-01', verdict, 'N']])
        calculation = json.loads(rows[-3]['calculation_json']); calculation['accumulated_route'].update(value=None, reasons=['missing_or_restricted_component'])
        calculation['comparison'] = 'no_valid_route'; rows[-3]['calculation_json'] = json.dumps(calculation)
        out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
        assert r['value'] == value and (value is not None or r['reasons'] == [QUARTER_CONTRADICTED])


def test_the_same_wrong_number_in_another_row_is_barred_and_a_clean_accumulated_route_takes_the_cell():
    # conference of 09/12/2026, part I: the accumulated route of the next year read the comparative column that repeats the wrong year to date
    rows, c = _contradicted_fixture(origins=('a', 'ytd-comparative'), same_year_to_date=['ytd-comparative'])
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and r['formula'] == 'sum_four_accepted_observation_quarters' and CONTRADICTED in r['calculation_warnings']
    # 008893 in 2023-09: the sums hold the wrong quarter alone (or a row that repeats it), the accumulated route reads other rows and is valid
    for alone, same in (('2023-06-30', []), ('alone', ['2023-06-30'])):
        rows, c = _contradicted_fixture(value=60, origins=('a', 'b'), selected=QUARTER_SUM, quarter_alone=alone, same_quarter_alone=same,
                                        verdicts=[['2023-10-01', 'quarter_alone_wrong', 'N']])
        _quarter_route(rows, origins=('2023-06-30', 'b'))
        out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
        assert r['value'] == 75 and r['formula'] == CONFIRMED and r['canonical_components'] == ['a', 'b'] and last(out, 'margin')['value'] == .75
        calculation = json.loads(r['calculation_json'])
        assert calculation['accepted_quarters_candidate']['decision'] == 'accumulated_route_quarter_sums_contradicted'
        assert 'confirmed_year_to_date' not in calculation['original_route']['accumulated_route']
    # the hard evidence inside the barred sum (the rejected derivation of the wrong quarter) is not the accumulated route's; outside it, it holds
    for mode in ('accepted_observation_quarters', 'accepted_series_complete'):
        for where, value in (('quarter_sum_route', 75), ('reported_route', None), ('accumulated_route', None)):
            rows, c = _contradicted_fixture(mode, value=60, origins=('a', 'b'), selected=QUARTER_SUM, quarter_alone='2023-06-30',
                                            verdicts=[['2023-10-01', 'quarter_alone_wrong', 'N']])
            _quarter_route(rows, origins=('2023-06-30', 'b'))
            calculation = json.loads(rows[-3]['calculation_json'])
            calculation[where]['rejected'] = {'continuity_not_applied': 'reported_period_reconciliation_conflict'}
            rows[-3]['calculation_json'] = json.dumps(calculation)
            out, _ = apply_contract(pl.DataFrame(rows), c)
            assert last(out)['value'] == value, (mode, where)
    # nothing of the guard is read: the cell and its calculation are left as they are
    rows, c = _contradicted_fixture(origins=('a', 'b'))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and not {CONTRADICTED, QUARTER_CONTRADICTED} & set(r['calculation_warnings'] or [])
    for bad in ({'same_year_to_date': 'x'}, {'same_quarter_alone': [1]}):
        rows, c = _contradicted_fixture(**bad)
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)

