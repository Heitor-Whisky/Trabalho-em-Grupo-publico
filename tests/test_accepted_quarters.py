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


@pytest.mark.parametrize('withdraw, value',[(True,None),(False,60)])
def test_an_empty_decision_that_withdraws_holds_also_over_the_value_the_engine_has(withdraw, value):
    # 026077 in 2025-06 (26/12/2026): the engine's own sum of four quarters mixes two presentations, and the exception only read empty cells
    rows,c=_break_fixture();rows[-3].update(value=60.,value_decimal='60',reasons=[],status='available',formula='engine')
    entry={'company_id':'C','consolidated':True,'reference_date':'2023-09-30','action':'empty','proof':'p'}|({'withdraw':True} if withdraw else {})
    c['accepted_quarters']['presentation_break_guard']['overrides']=[entry]
    out,_=apply_contract(pl.DataFrame(rows),c);r=last(out)
    assert r['value']==value
    if withdraw:
        assert 'accepted_quarters_presentation_break_route_contradicted_by_documents' in r['reasons']
        assert '"withdrawn_by_person"' in r['calculation_json']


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


@pytest.mark.parametrize('superseded, value', [({'2022-12-31': '2023-03-09'}, 71.5), ({'2022-12-31': '2023-03-09', 'C|ITR|2023-06-30|1|d9': '2023-10-31'}, None),
                                               ({'2022-12-31': '2023-03-09', 'C|ITR|2023-06-30|1|d9': '2023-11-02'}, 71.5)])
def test_a_proven_value_does_not_depend_on_the_quarters_only_on_its_own_documents(superseded, value):
    # 024392 in 2024-03 (26/12/2026): the fourth quarter of 2023 is from the first DFP, replaced before the cutoff; the proven value reads the second one
    rows, c = _break_fixture(date='2022-12-31'); rows[-3]['calculation_json'] = json.dumps(_trail_shape('75'))
    c['accepted_quarters']['presentation_break_guard']['overrides'] = [_proven()]
    c['accepted_quarters']['superseded_version_guard'] = {'version': 'g', 'superseded': superseded}
    r = last(apply_contract(pl.DataFrame(rows), c)[0])
    assert r['value'] == value and (value is not None or SUPERSEDED in r['reasons'])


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


REREAD = 'accepted_quarter_reread_in_version_in_force_at_cutoff'


def _reread_fixture(mode='accepted_series_complete', later=('20', 'annual-v2'), filed='2023-03-09', calculation=None, undated=(),
                    proof=(['2023-08-10', '35', 'nine-next-year'],)):
    # 014346 in 2024-09 (09/12/2026): the fourth quarter is the annual minus the nine months; the annual was refiled before the cell's cutoff
    rows, c = fixture(); c['accepted_quarters']['mode'] = mode
    c['accepted_quarters']['superseded_version_guard'] = {'version': 'g', 'superseded': {'2022-12-31': filed}, 'reread_in_force': {
        'versions': {'2022-12-31': [[filed, 'DFP-v2']]}, 'undated': list(undated),
        # the nine months, which no version changed, are repeated by a document filed after the new annual and before the cell's cutoff
        'proofs': {'of': {'nine': 0}, 'lists': [list(proof)]},
        'rows': {'annual': {'document_key': '2022-12-31', 'value': '25', 'later': [list(later)]}}}}
    leaf = lambda *ids: {'method': 'reported', 'equivalent_candidates': list(ids)}
    rows[0]['calculation_json'] = json.dumps(calculation or {'method': 'annual_minus_nine_months', 'weights': [1, -1], 'inputs': [leaf('annual'), leaf('nine')],
        'operand_status': [{'selected': True, 'reasons': [], 'origins': ['annual'], 'value': '25'}, {'selected': True, 'reasons': [], 'origins': ['nine'], 'value': '35'}]})
    return rows, c


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_quarter_of_a_superseded_document_is_computed_again_from_the_version_in_force(mode):
    rows, c = _reread_fixture(mode)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 55 and r['formula'] == 'sum_four_accepted_observation_quarters' and REREAD in r['calculation_warnings']  # 20 - 35 in place of 25 - 35
    assert 'DFP-v2' in r['component_documents'] and '2022-12-31' not in r['component_documents']
    assert 'annual-v2' in r['canonical_components'] and 'nine' in r['canonical_components'] and 'annual' not in r['canonical_components']
    candidate = json.loads(r['calculation_json'])['accepted_quarters_candidate']
    assert candidate['decision'] == 'selected' and candidate['blockers'] == [] and candidate['superseded_documents'] == {'2022-12-31': '2023-03-09'}
    assert candidate['reread_in_version_in_force'] == [{'reference_date': '2022-12-31', 'accepted_value_decimal': '-10', 'value_decimal': '-15',
        'canonical_components': ['annual-v2', 'nine'], 'component_documents': ['DFP-v2'], 'rows_changed': ['annual'],
        'unchanged_side_proven': [{'rows': ['nine'], 'proven_by': 'nine-next-year', 'filed': '2023-08-10', 'after': '2023-03-09'}]}]
    assert candidate['components'][0]['value'] == -10 and last(out, 'margin')['value'] == .55
    # the reported quarter the engine kept against a rejected difference, and a row that no later version changes
    rows, c = _reread_fixture(mode, calculation={'reported': {'method': 'reported', 'equivalent_candidates': ['other']}, 'rejected_derivation': {'method': 'x'}})
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and REREAD in r['calculation_warnings'] and 'DFP-v2' in r['component_documents']


@pytest.mark.parametrize('change,cause', [
    ({'later': (None, None)}, 'row_absent_or_unavailable_in_version_in_force'),
    ({'undated': ('2022-12-31',)}, 'later_version_without_filing_date'),
    ({'calculation': {'method': 'something_else', 'inputs': []}}, 'calculation_node_unknown'),
    # two operands without their recorded values: the accepted value of the row that changes cannot be checked
    ({'calculation': {'method': 'cash_ppe_plus_intangibles', 'weights': [1, 1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual']},
                                                                                              {'method': 'reported', 'equivalent_candidates': ['nine']}]}},
     'accepted_value_of_changed_row_not_recorded'),
    ({'calculation': {'method': 'd', 'weights': [1, -1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual']}, {'method': 'reported', 'equivalent_candidates': ['nine']}],
                      'operand_status': [{'value': '26'}, {'value': '35'}]}}, 'recorded_value_not_reproduced_by_its_operands'),
    ({'calculation': {'method': 'd', 'weights': [1, -1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual']}, {'method': 'reported', 'equivalent_candidates': ['nine']}],
                      'operand_status': [{'value': '24'}, {'value': '34'}]}}, 'row_value_differs_from_the_accounts_table'),
    ({'calculation': {'method': 'd', 'weights': [1, -1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual', 'twin']}, {'method': 'reported', 'equivalent_candidates': ['nine']}],
                      'operand_status': [{'value': '25'}, {'value': '35'}]}}, 'rows_of_one_window_disagree_in_version_in_force')])
def test_a_quarter_that_cannot_be_computed_again_keeps_the_sum_blocked_with_its_cause(change, cause):
    rows, c = _reread_fixture(**change)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and SUPERSEDED in r['reasons']
    candidate = json.loads(r['calculation_json'])['accepted_quarters_candidate']
    assert SUPERSEDED in candidate['blockers'] and candidate['not_reread_in_version_in_force'] == {'reference_date': '2022-12-31', 'cause': cause}
    assert candidate['value_decimal'] == '60'  # the blocked sum stays visible


def test_the_version_in_force_follows_the_cutoff_and_a_malformed_list_is_refused():
    rows, c = _reread_fixture(proof=(['2023-08-10', '99', 'old'], ['2023-10-15', '35', 'nine-next-year'], ['2023-12-05', '1', 'late']))
    c['accepted_quarters']['superseded_version_guard']['reread_in_force']['versions']['2022-12-31'] = [['2023-03-09', 'DFP-v2'], ['2023-10-01', 'DFP-v3'], ['2023-12-01', 'DFP-v4']]
    c['accepted_quarters']['superseded_version_guard']['reread_in_force']['rows']['annual']['later'] = [['20', 'annual-v2'], ['22', 'annual-v3'], ['99', 'annual-v4']]
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 57 and 'DFP-v3' in r['component_documents'] and 'annual-v3' in r['canonical_components']  # the third version, filed before 2023-11-01
    good = {'versions': {}, 'rows': {}, 'undated': []}
    for bad in ({'versions': {}, 'rows': {}}, {'versions': {}, 'rows': {'x': {'document_key': 'd', 'later': []}}, 'undated': []},
                good, good | {'proofs': {'of': {'x': 0}, 'lists': []}}, good | {'proofs': {'of': {}, 'lists': [[['2023', '1', 'x']]]}},  # the guard before the proofs: prepare again
                {'versions': {'d': [['2023-01-01', 'e']]}, 'rows': {'x': {'document_key': 'd', 'value': '1', 'later': []}}, 'undated': []}):
        rows, c = _reread_fixture()
        c['accepted_quarters']['superseded_version_guard']['reread_in_force'] = bad
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)


BOTH_DIFFER = 'both_sides_restated_later_document_differs'


@pytest.mark.parametrize('nine,annual,on,cause', [
    ((), (), True, None),  # no later document: neither proof nor counterproof
    ((['2023-08-10', '33', 'nine-next-year'],), (), True, None),  # the later document repeats the nine months in force
    ((['2023-08-10', '35', 'nine-next-year'],), (), True, BOTH_DIFFER),  # it brings another value (here the one the ITR left)
    ((), (['2023-08-10', '21', 'annual-next-year'],), True, BOTH_DIFFER),  # the same for the annual side
    ((['2023-08-10', '33', 'nine-next-year'],), (['2023-08-10', '21', 'annual-next-year'],), True, BOTH_DIFFER),  # one side contradicted is enough
    ((['2023-04-01', '35', 'same-day'],), (), True, None),  # filed with the later of the two versions in force: not after it
    ((['2023-03-20', '35', 'between'],), (), True, None),  # after the new annual and before the new ITR: not after the later of the two
    ((['2023-11-02', '35', 'after-cutoff'],), (), True, None),
    ((['2023-08-10', None, None],), (), True, None),  # ambiguous in the later document: it does not contradict
    ((['2023-05-01', '35', 'first'], ['2023-08-10', '33', 'next-year']), (), True, None),  # the latest counts
    ((['2023-05-01', '33', 'first'], ['2023-08-10', '35', 'next-year']), (), True, BOTH_DIFFER),
    ((['2023-08-10', '35', 'nine-next-year'],), (), False, None),  # the rule off, and a guard prepared before it: as before
    ((['2023-08-10', '35', 'nine-next-year'],), (), None, None)])
def test_a_difference_with_both_sides_changed_is_blocked_only_when_a_later_document_differs(nine, annual, on, cause):
    # researcher's decision of 09/12/2026 ("Barrar se houver linha diferente", measurement L): the annual refiled on 2023-03-09 and the ITR of
    # the third quarter on 2023-04-01; 022187 in 2020-09 keeps its value because the ITR of the next year repeats the nine months in force
    rows, c = _reread_fixture()
    guard = c['accepted_quarters']['superseded_version_guard']['reread_in_force']
    guard['versions']['ITR'] = [['2023-04-01', 'ITR-v2']]; guard['rows']['nine'] = {'document_key': 'ITR', 'value': '35', 'later': [['33', 'nine-v2']]}
    guard['proofs'] = {'of': {'nine': 0, 'annual': 1}, 'lists': [list(nine), list(annual)]}
    if on is not None:
        guard['block_both_sides_when_later_differs'] = on
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    candidate = json.loads(r['calculation_json'])['accepted_quarters_candidate']
    if cause:
        assert r['value'] is None and SUPERSEDED in r['reasons']
        assert candidate['not_reread_in_version_in_force'] == {'reference_date': '2022-12-31', 'cause': cause}
    else:
        assert r['value'] == 57 and REREAD in r['calculation_warnings']  # 20 - 33 in place of 25 - 35
        assert 'unchanged_side_proven' not in candidate['reread_in_version_in_force'][0]
    guard['block_both_sides_when_later_differs'] = 'sim'
    c['accepted_quarters']['superseded_version_guard']['reread_in_force'] = dict(guard)  # another list: checked again
    with pytest.raises(ValueError):
        apply_contract(pl.DataFrame(rows), c)


def _annual_minus_nine():
    leaf = lambda *ids: {'method': 'reported', 'equivalent_candidates': list(ids)}
    return {'method': 'annual_minus_nine_months', 'weights': [1, -1], 'inputs': [leaf('annual'), leaf('nine')],
            'operand_status': [{'selected': True, 'reasons': [], 'origins': ['annual'], 'value': '25'}, {'selected': True, 'reasons': [], 'origins': ['nine'], 'value': '35'}]}


@pytest.mark.parametrize('calculation,accepted,expected', [
    # conference of 09/12/2026 on the trail: the engine wraps the quarter in the indicator's node, which records weights and no operand values
    ({'method': 'mapped:ebit', 'weights': [1], 'inputs': [_annual_minus_nine()], 'mapping_source': 'x', 'codes': ['3.05']}, -10, 55),
    ({'method': 'mapped:income_tax', 'weights': [-1], 'inputs': [_annual_minus_nine()], 'mapping_source': 'x'}, 10, 85),  # the sign of the mapping
    ({'method': 'DVA_result_DDA_primary_with_statement_scope_checks', 'weights': [1, 0, 0], 'inputs': [_annual_minus_nine(), {'method': 'validator'}, {'x': 1}]}, -10, 55),
    ({'method': 'cash_ppe_plus_intangibles', 'weights': [1, 1], 'inputs': [_annual_minus_nine(), {'method': 'reported', 'equivalent_candidates': ['other']}]}, -10, 55),
    ({'method': 'mapped:ebit', 'weights': [1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual']}]}, 25, 90)])
def test_the_nodes_the_engine_writes_around_a_quarter_are_read_by_their_weights(calculation, accepted, expected):
    rows, c = _reread_fixture(calculation=calculation)
    rows[0].update(value=accepted, value_decimal=str(accepted))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == expected and REREAD in r['calculation_warnings']


@pytest.mark.parametrize('proof,cause', [
    ((), 'unchanged_side_of_difference_without_later_row_at_cutoff'),
    ((['2023-03-09', '35', 'same-day'],), 'unchanged_side_of_difference_without_later_row_at_cutoff'),  # filed with the new annual: not after it
    ((['2023-02-01', '35', 'before'], ['2023-11-02', '35', 'after-cutoff']), 'unchanged_side_of_difference_without_later_row_at_cutoff'),
    ((['2023-05-01', '35', 'first'], ['2023-08-10', '12', 'next-year']), 'unchanged_side_of_difference_differs_in_later_document'),  # the latest counts
    ((['2023-08-10', None, None],), 'unchanged_side_of_difference_later_row_ambiguous')])
def test_a_difference_with_one_side_changed_is_read_again_only_with_proof_of_the_other_side(proof, cause):
    # researcher's decision of 09/12/2026 ("Só com prova dos nove meses"): 015539, the annual refiled in another presentation minus the nine
    # months of the ITR that was not refiled gave -2,148,915 thousand of intangible capex; 014346 2024-09: the ITR of the next year brings
    # the nine months as 585,473 thousand, not the 742,276 of the accepted ITR
    rows, c = _reread_fixture(proof=proof)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and SUPERSEDED in r['reasons']
    candidate = json.loads(r['calculation_json'])['accepted_quarters_candidate']
    assert candidate['not_reread_in_version_in_force'] == {'reference_date': '2022-12-31', 'cause': cause}


def test_the_proof_is_asked_only_of_a_difference_with_exactly_one_side_changed():
    guard = lambda c: c['accepted_quarters']['superseded_version_guard']['reread_in_force']
    # the row of the unchanged side has no list at all (a comparative column, an account far from the guard)
    rows, c = _reread_fixture(); guard(c)['proofs'] = {'of': {}, 'lists': []}
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] is None
    # both sides change: nothing to prove (the two documents were refiled)
    rows, c = _reread_fixture(); guard(c)['proofs'] = {'of': {}, 'lists': []}
    guard(c)['versions']['ITR'] = [['2023-04-01', 'ITR-v2']]; guard(c)['rows']['nine'] = {'document_key': 'ITR', 'value': '35', 'later': [['33', 'nine-v2']]}
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 57  # 20 - 33 in place of 25 - 35
    # the other document was refiled with the same nine months before the new annual: it did not change, and its later version is not a proof
    rows, c = _reread_fixture(proof=(['2023-02-01', '35', 'nine-v2'],))
    guard(c)['versions']['ITR'] = [['2023-02-01', 'ITR-v2']]; guard(c)['rows']['nine'] = {'document_key': 'ITR', 'value': '35', 'later': [['35', 'nine-v2']]}
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] is None
    # the new annual repeats the number of the row at this cutoff (it changes in a version after it): no side changes, nothing to prove
    rows, c = _reread_fixture(later=('25', 'annual-v2')); guard(c)['proofs'] = {'of': {}, 'lists': []}
    guard(c)['versions']['2022-12-31'].append(['2023-12-01', 'DFP-v3']); guard(c)['rows']['annual']['later'].append(['20', 'annual-v3'])
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 60
    # a quarter that is not a difference (the quarter alone of the ITR) is read again without proof
    rows, c = _reread_fixture(calculation={'method': 'mapped:ebit', 'weights': [1], 'inputs': [{'method': 'reported', 'equivalent_candidates': ['annual']}]})
    guard(c)['proofs'] = {'of': {}, 'lists': []}; rows[0].update(value=25, value_decimal='25')
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 90
    # a sum of two rows of the same period is not a difference of two periods
    rows, c = _reread_fixture(calculation={'method': 'cash_ppe_plus_intangibles', 'weights': [1, 1], 'inputs': [
        {'method': 'reported', 'equivalent_candidates': ['annual']}, {'method': 'reported', 'equivalent_candidates': ['nine']}],
        'operand_status': [{'value': '25'}, {'value': '35'}]})
    guard(c)['proofs'] = {'of': {}, 'lists': []}; rows[0].update(value=60, value_decimal='60')
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert last(out)['value'] == 125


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
    # 010472 in 2015-09: the next ITR closed with neither row, so its own year to date, which the accumulated route reads, proves nothing; where
    # there is no next ITR at all (the third quarter of the exercise: 020036 in 2022-09) the accumulated route reads other documents and stands
    for verdicts, value in (([['2023-10-01', 'inconclusive', 'N']], None), ([], 75)):
        rows, c = _contradicted_fixture(value=60, origins=('a', 'b'), selected=QUARTER_SUM, quarter_alone='2023-06-30', verdicts=verdicts)
        _quarter_route(rows, origins=('2023-06-30', 'b'))
        out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
        assert r['value'] == value and (value is not None or r['reasons'] == [QUARTER_CONTRADICTED])
    # nothing of the guard is read: the cell and its calculation are left as they are
    rows, c = _contradicted_fixture(origins=('a', 'b'))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and not {CONTRADICTED, QUARTER_CONTRADICTED} & set(r['calculation_warnings'] or [])
    for bad in ({'same_year_to_date': 'x'}, {'same_quarter_alone': [1]}):
        rows, c = _contradicted_fixture(**bad)
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)



FIRST_CONTRADICTED = 'accumulated_route_reads_row_of_first_quarter_contradicted_by_next_itr'
FIRST_QUARTER_CONTRADICTED = 'quarter_sum_reads_row_of_first_quarter_contradicted_by_next_itr'
# the first quarter of the exercise (the row '2023-03-31', which the sum of the quarters reads) and the two rows of the ITR of the second quarter
# that contradict it: its six months ('ytd', which the accumulated route reads) and its quarter alone; the ITR of the second quarter was filed on
# 2023-08-10 and the cell's cutoff is 2023-11-01
FIRST_ENTRY = {'case': 'sinal_trocado', 'first_quarter': '2023-03-31', 'document_key': 'D1', 'next_itr': 'D2', 'since': '2023-08-10', 'year_to_date': 'ytd',
               'quarter_alone': 'alone', 'verdicts': []}


def _first_quarter_fixture(mode='accepted_series_complete', conflict=False, **entry):
    # by default the engine took its accumulated route (75), which reads the six months of the next ITR; with ``conflict`` its two routes had a
    # value and disagreed (the sum, 60, reads the first quarter)
    rows, c = (_contradicted_fixture(mode, value=None, selected=QUARTER_SUM, reasons=['valid_ttm_routes_disagree']) if conflict else _contradicted_fixture(mode))
    if conflict:
        _quarter_route(rows, origins=('2023-03-31', 'b'))
    c['accepted_quarters']['accumulated_contradiction_guard'] = {'version': 'acumulado-teste', 'contradicted': {}, 'first_quarter': [FIRST_ENTRY | entry]}
    return rows, c


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_before_the_next_itr_is_filed_the_first_quarter_stands(mode):
    # researcher's decision of 09/12/2026 (card K): the contradiction starts when the ITR of the second quarter is filed; a cell whose cutoff is
    # before that date knew nothing against the first quarter
    rows, c = _first_quarter_fixture(mode, since='2023-11-02')
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and not {FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED} & set(r['calculation_warnings'] or [])
    assert 'contradicted_rows' not in json.loads(r['calculation_json'])['accepted_quarters_candidate']
    # the sum of the accepted quarters, which holds the first quarter, is taken as before
    rows, c = _first_quarter_fixture(mode, since='2023-11-02')
    calculation = json.loads(rows[-3]['calculation_json']); calculation['accumulated_route'].update(value=None, reasons=['missing_or_restricted_component'])
    rows[-3].update(value=None, value_decimal=None, reasons=['missing_or_restricted_component'], calculation_json=json.dumps(calculation))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and r['formula'] == 'sum_four_accepted_observation_quarters' and '2023-03-31' in r['canonical_components']


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
@pytest.mark.parametrize('verdicts', [[], [['2023-11-02', 'first_quarter_wrong', 'D3']], [['2023-10-01', 'inconclusive', 'D3']],
                                      [['2023-10-01', 'first_quarter_wrong', 'D3'], ['2023-10-20', 'next_document_wrong', 'N']]])
def test_from_the_next_itr_until_a_verdict_neither_the_first_quarter_nor_the_next_itr_is_read(mode, verdicts):
    # without the ITR of the third quarter at the cutoff, with an inconclusive one, or with verdicts that name both sides (025704 in 2020: the
    # ITR of the third quarter and a restated row disagree), the two routes are barred and the cell is empty with the cause
    rows, c = _first_quarter_fixture(mode, verdicts=verdicts)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED] and last(out, 'margin')['value'] is None
    assert any(x['variable'] == 'flow_ttm' and x['previous_value'] == 75 and x['value'] is None for x in changes.to_dicts())
    calculation = json.loads(r['calculation_json'])
    candidate = calculation['accepted_quarters_candidate']
    assert candidate['decision'] == 'candidate_restricted' and candidate['blockers'] == [FIRST_QUARTER_CONTRADICTED]
    state = 'inconclusive' if verdicts and verdicts[0][0] <= '2023-11-01' else 'undecided'
    evidence = candidate['contradicted_rows']['2023-03-31']
    assert evidence['state'] == state and evidence['first_quarter'] == '2023-03-31' and evidence['since'] == '2023-08-10' and evidence['next_itr'] == 'D2'
    route = calculation['original_route']['accumulated_route']
    assert route['reasons'] == [FIRST_CONTRADICTED] and route['withdrawn_value'] == '75' and route['contradicted_rows']['ytd']['state'] == state
    from marketdata.services import profit_identity
    from marketdata.services.gap_diagnostics import REASON_CAUSE
    assert profit_identity.candidates(r, '2023-09-30') == {}
    assert REASON_CAUSE[FIRST_CONTRADICTED] == REASON_CAUSE[FIRST_QUARTER_CONTRADICTED] == 'route_disagreement'
    # the engine's two routes had a value: both are marked, each with its cause
    rows, c = _first_quarter_fixture(mode, conflict=True, verdicts=verdicts)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED, 'valid_ttm_routes_disagree']
    assert json.loads(r['calculation_json'])['original_route']['quarter_sum_route']['reasons'] == [FIRST_QUARTER_CONTRADICTED]


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_first_quarter_the_third_quarter_proves_wrong_is_barred_and_the_accumulated_route_holds_the_implied_one(mode):
    # nine months minus the third quarter alone confirm the six months of the next ITR: the first quarter filed stays barred, and the accumulated
    # route, which reads those six months (the first quarter they imply is inside them), gives the cell
    verdicts = [['2023-10-01', 'first_quarter_wrong', 'D3']]
    rows, c = _first_quarter_fixture(mode, conflict=True, verdicts=verdicts)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == CONFIRMED and r['canonical_components'] == ['a', 'ytd'] and r['hypothesis_dependent']
    assert {CONFIRMED, FIRST_QUARTER_CONTRADICTED} <= set(r['calculation_warnings']) and FIRST_CONTRADICTED not in r['calculation_warnings']
    calculation = json.loads(r['calculation_json'])
    assert calculation['accepted_quarters_candidate']['decision'] == 'accumulated_route_quarter_sums_contradicted'
    assert calculation['accepted_quarters_candidate']['contradicted_rows']['2023-03-31']['next_document'] == 'D3'
    assert calculation['original_route']['accumulated_route']['reasons'] == []
    assert calculation['original_route']['quarter_sum_route']['reasons'] == [FIRST_QUARTER_CONTRADICTED]
    # the value already was the accumulated route: it stays, unmarked
    rows, c = _first_quarter_fixture(mode, verdicts=verdicts)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and FIRST_CONTRADICTED not in (r['calculation_warnings'] or [])
    # without a valid accumulated route the cell is empty: the sums hold the first quarter proved wrong
    rows, c = _first_quarter_fixture(mode, verdicts=verdicts)
    calculation = json.loads(rows[-3]['calculation_json']); calculation['accumulated_route'].update(value=None, reasons=['missing_or_restricted_component'])
    rows[-3].update(value=None, value_decimal=None, reasons=['missing_or_restricted_component'], calculation_json=json.dumps(calculation))
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == ['missing_or_restricted_component', FIRST_QUARTER_CONTRADICTED]


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_a_next_itr_the_third_quarter_proves_wrong_is_barred_and_the_first_quarter_stands(mode):
    # nine months minus the third quarter alone confirm the first quarter filed plus the second quarter alone: the first quarter is read again
    # (the sum of the accepted quarters holds it) and the six months of the next ITR, which the accumulated route reads, stay barred
    verdicts = [['2023-10-01', 'next_document_wrong', 'D3']]
    rows, c = _first_quarter_fixture(mode, verdicts=verdicts)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 60 and r['formula'] == 'sum_four_accepted_observation_quarters' and '2023-03-31' in r['canonical_components']
    assert FIRST_CONTRADICTED in r['calculation_warnings'] and FIRST_QUARTER_CONTRADICTED not in r['calculation_warnings']
    calculation = json.loads(r['calculation_json'])
    assert calculation['original_route']['accumulated_route']['reasons'] == [FIRST_CONTRADICTED] and 'contradicted_rows' not in calculation['accepted_quarters_candidate']
    # the quarter alone of the next ITR is barred with its six months: a sum that reads it is out too
    rows, c = _first_quarter_fixture(mode, verdicts=verdicts, quarter_alone='2023-06-30')
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED]


def test_a_row_that_repeats_the_first_quarter_is_barred_with_it_and_a_malformed_section_is_refused():
    # the comparative column of the next year repeats the wrong first quarter with another canonical_id (the twin): the routes that read it
    # follow the same entry, from the same date
    for change, value in (({}, None), ({'verdicts': [['2023-10-01', 'first_quarter_wrong', 'D3']]}, 75), ({'since': '2023-11-02'}, 60)):  # before the date the sum that holds the twin stands
        rows, c = _first_quarter_fixture(conflict=True, first_quarter='q1-of-the-itr', same_first_quarter=['2023-03-31'], **change)
        out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
        assert r['value'] == value and (value is not None or {FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED} <= set(r['reasons']))
    # the twins of the two rows of the next ITR (its comparative in the next year)
    rows, c = _first_quarter_fixture(year_to_date='six', same_year_to_date=['ytd'], same_quarter_alone=['2023-06-30'])
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED]
    # a row in both rules keeps the cause of the contradiction inside the document
    rows, c = _first_quarter_fixture()
    c['accepted_quarters']['accumulated_contradiction_guard']['contradicted'] = {'ytd': ENTRY | {'verdicts': []}}
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] is None and r['reasons'] == [CONTRADICTED, FIRST_QUARTER_CONTRADICTED]
    # nothing of the section is read: the cell is left as it is
    rows, c = _first_quarter_fixture(first_quarter='x', year_to_date='y', quarter_alone='z')
    out, _ = apply_contract(pl.DataFrame(rows), c); r = last(out)
    assert r['value'] == 75 and r['formula'] == ACCUMULATED and not {FIRST_CONTRADICTED, FIRST_QUARTER_CONTRADICTED} & set(r['calculation_warnings'] or [])
    for bad in ({'since': None}, {'since': '2023-08'}, {'first_quarter': ''}, {'year_to_date': None}, {'next_itr': 1}, {'verdicts': 'x'},
                {'verdicts': [['2023-10-01', 'accumulated_wrong', 'D3']]}, {'same_first_quarter': 'x'}, {'same_year_to_date': [1]}):
        rows, c = _first_quarter_fixture(**bad)
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)
    rows, c = _first_quarter_fixture()
    c['accepted_quarters']['accumulated_contradiction_guard']['first_quarter'] = {'x': FIRST_ENTRY}
    with pytest.raises(ValueError):
        apply_contract(pl.DataFrame(rows), c)


FIRST_IMPLIED = 'first_quarter_implied_by_next_itr_after_contradiction'
FIRST_NOT_IMPLIED = 'first_quarter_proven_wrong_by_next_itr_not_implied'
PROVEN = [['2023-10-01', 'first_quarter_wrong', 'D3']]


def _implied_fixture(mode='accepted_series_complete', known='2023-11-01', value='20', calculation=None, **entry):
    # the quarterly cell of the first quarter (2023-03-31) reads the row '2023-03-31', filed with 20; the ITR of the second quarter, filed on
    # 2023-08-10, implies -21 (its six months minus its quarter alone) and the ITR of the third quarter, filed on 2023-10-01, proves the first
    # quarter wrong. ``known``: the knowledge date of the cell (2023-05-01 in the point-in-time panel; later in a view that knows more)
    rows, c = _first_quarter_fixture(mode, conflict=True, **({'verdicts': PROVEN, 'end_date': '2023-03-31', 'implied': '-21',
                                                               'first_quarter_values': {'2023-03-31': '20'}} | entry))
    for r in rows[4:8]:
        r['knowledge_date'] = known
    rows[4].update(value=float(value), value_decimal=value,
                   calculation_json=json.dumps(calculation or {'reported': {'method': 'reported', 'equivalent_candidates': ['2023-03-31']}, 'rejected_derivation': {}}))
    c['recipes'].append({'variable': 'margin', 'components': ['flow_quarter', 'revenue_ttm'], 'operation': 'ratio', 'formula': 'quarter/revenue',
                         'positive_components': False})
    return rows, c


def first(out, variable='flow_quarter'):
    return out.filter((pl.col('reference_date') == '2023-03-31') & (pl.col('variable') == variable)).row(0, named=True)


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_the_quarterly_cell_of_a_first_quarter_proven_wrong_takes_what_the_next_itr_implies_with_a_mark(mode):
    # researcher's decision of 09/12/2026, 17:06 UTC (card "Trocar pelo implícito, com marca")
    rows, c = _implied_fixture(mode)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = first(out)
    assert r['value'] == -21 and r['value_decimal'] == '-21' and r['formula'] == r['calculation_route'] == FIRST_IMPLIED and r['hypothesis_dependent']
    assert r['reasons'] == [] and FIRST_IMPLIED in r['calculation_warnings'] and r['negative_value_flag']
    # the row filed stays among the components, with the two rows of the next ITR and its document
    assert r['canonical_components'] == ['2023-03-31', 'alone', 'ytd'] and r['component_documents'] == ['2023-03-31', 'D2']
    assert [h['hypothesis'] for h in json.loads(r['hypotheses_json'])] == [FIRST_IMPLIED] and json.loads(r['hypotheses_json'])[0]['cutoff'] == '2023-11-01'
    calculation = json.loads(r['calculation_json'])
    assert calculation['method'] == FIRST_IMPLIED and calculation['filed_value_decimal'] == '20' and calculation['value_decimal'] == '-21'
    assert calculation['first_quarter_rows'] == {'2023-03-31': {
        'first_quarter': '2023-03-31', 'case': 'sinal_trocado', 'document_key': 'D1', 'next_itr': 'D2', 'since': '2023-08-10', 'year_to_date': 'ytd',
        'quarter_alone': 'alone', 'filed_value_decimal': '20', 'implied_value_decimal': '-21', 'proven_by': PROVEN[0]}}
    assert calculation['original_route']['reported']['equivalent_candidates'] == ['2023-03-31']
    assert {'company_id': 'C', 'reference_date': '2023-03-31', 'variable': 'flow_quarter', 'previous_value': 20.0, 'value': -21.0,
            'contract_version': 'accepted-v1'} in changes.to_dicts()
    # what depends on the cell is computed again by its recipe
    assert first(out, 'margin')['value'] == -0.21
    # the twelve months are as they already were: the sums still hold the row proved wrong and give way to the accumulated route (75), which
    # holds the implied first quarter inside the six months; nothing is corrected twice
    without, _ = apply_contract(pl.DataFrame(_implied_fixture(mode, implied=None)[0]), _implied_fixture(mode, implied=None)[1])
    assert first(without)['value'] == 20 and first(without)['formula'] == 'old'
    assert last(out)['value'] == 75 and last(out)['formula'] == CONFIRMED
    # (the digest of the settings is the only difference: the guard of ``without`` does not carry the implied value)
    same = lambda frame: frame.filter(pl.col('reference_date') != '2023-03-31').drop('ttm_policy_sha256', strict=False)
    assert same(out).equals(same(without))
    # the whole-frame pass gives the same rows and change records, and a second pass of the contract leaves the cell as it is
    from marketdata.services.analytical_contract import _apply_contract_whole
    whole, whole_changes = _apply_contract_whole(pl.DataFrame(rows), c)
    assert whole.equals(out) and whole_changes.equals(changes)
    again, again_changes = apply_contract(out, c); r = first(again)
    assert r['value'] == -21 and len(json.loads(r['hypotheses_json'])) == 1 and json.loads(r['calculation_json']) == calculation
    assert not [x for x in again_changes.to_dicts() if x['variable'] == 'flow_quarter']


@pytest.mark.parametrize('known, verdicts', [('2023-05-01', PROVEN),  # the point-in-time cell: known before the next ITR was filed
                                             ('2023-09-30', PROVEN),  # after the contradiction, before the verdict
                                             ('2023-11-01', [['2023-11-02', 'first_quarter_wrong', 'D3']]),  # the verdict comes after the cell
                                             ('2023-11-01', [['2023-10-01', 'next_document_wrong', 'D3']]),  # the first quarter filed stands
                                             ('2023-11-01', [['2023-10-01', 'inconclusive', 'D3']]), ('2023-11-01', []),
                                             ('2023-11-01', PROVEN + [['2023-10-20', 'next_document_wrong', 'N']])])  # both sides named
def test_a_cell_known_before_the_verdict_or_without_the_verdict_keeps_the_first_quarter_filed(known, verdicts):
    # no information from the future: the verdict in force is the last one filed on or before the cell's own knowledge date. Undecided and
    # inconclusive, the quarterly cell is what the engine wrote (the routes of twelve months are the ones barred)
    rows, c = _implied_fixture(known=known, verdicts=verdicts)
    text = rows[4]['calculation_json']
    out, changes = apply_contract(pl.DataFrame(rows), c); r = first(out)
    assert r['value'] == 20 and r['formula'] == 'old' and r['canonical_components'] == ['2023-03-31'] and r['calculation_json'] == text
    assert not r['hypothesis_dependent'] and not r.get('calculation_warnings') and r['hypotheses_json'] == '[]'
    assert not [x for x in changes.to_dicts() if x['variable'] == 'flow_quarter'] and first(out, 'margin')['value'] == 0.2


def test_only_the_cell_of_the_first_quarter_that_reads_the_wrong_row_is_traded():
    # a company without a contradiction, a cell that reads other rows, a quarter of another date, a guard of before this decision: nothing changes
    for change in ({'first_quarter': 'x', 'first_quarter_values': {'x': '20'}}, {'end_date': '2022-12-31'}, {'end_date': '2023-06-30'},
                   {'implied': None, 'end_date': None, 'first_quarter_values': None}):
        rows, c = _implied_fixture(**change)
        out, changes = apply_contract(pl.DataFrame(rows), c)
        assert [x for x in changes.to_dicts() if x['variable'] == 'flow_quarter'] == []
        assert out.filter(pl.col('variable') == 'flow_quarter')['value'].to_list() == [-10, 20, 30, 40]
        assert out.filter(pl.col('variable') == 'flow_quarter')['formula'].unique().to_list() == ['old']
    rows, c = _implied_fixture()
    del c['accepted_quarters']['accumulated_contradiction_guard']
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert first(out)['value'] == 20 and first(out)['formula'] == 'old'
    # the row that repeats the wrong first quarter (the twin: the comparative column of the next year), read as the quarter, follows it, from
    # its own value; another version of the next ITR that contradicts the row and is not proven right keeps the number filed
    twin = {'first_quarter': 'q1-of-the-itr', 'same_first_quarter': ['2023-03-31'], 'first_quarter_values': {'q1-of-the-itr': '20', '2023-03-31': '20.5'}}
    rows, c = _implied_fixture(value='20.5', **twin)
    out, _ = apply_contract(pl.DataFrame(rows), c); r = first(out)
    assert r['value'] == -21 and r['formula'] == FIRST_IMPLIED and json.loads(r['calculation_json'])['first_quarter_rows']['2023-03-31']['first_quarter'] == 'q1-of-the-itr'
    rows, c = _implied_fixture()
    pairs = c['accepted_quarters']['accumulated_contradiction_guard']['first_quarter']
    pairs.append(pairs[0] | {'next_itr': 'D2-v2', 'since': '2023-09-01', 'verdicts': [], 'implied': '-22'})
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert first(out)['value'] == 20 and first(out)['formula'] == 'old'
    # proven right too, the last version filed of the next ITR gives the number
    pairs[1]['verdicts'] = PROVEN
    out, _ = apply_contract(pl.DataFrame(rows), c)
    assert first(out)['value'] == -22 and json.loads(first(out)['calculation_json'])['first_quarter_rows']['2023-03-31']['next_itr'] == 'D2-v2'


LEAF = {'method': 'reported', 'equivalent_candidates': ['2023-03-31']}


@pytest.mark.parametrize('value, calculation, expected, cause', [
    ('-20', {'method': 'mapped:x', 'weights': [-1], 'inputs': [LEAF]}, 21, None),  # the weight the calculation records, never a guess
    ('25', {'method': 'mapped:x', 'weights': [1, 1], 'inputs': [LEAF, {'method': 'reported', 'equivalent_candidates': ['other']}],
            'operand_status': [{'value': '20'}, {'value': '5'}]}, -16, None),
    ('20', {'method': 'a_node_this_module_does_not_know'}, 20, 'calculation_node_unknown'),
    ('20', {'method': 'same_document_exact_window', 'reported': LEAF}, 20, 'calculation_node_unknown'),
    ('19', LEAF, 19, 'row_value_differs_from_the_accounts_table'),  # a value the controls rewrote is not traded
    ('20', {'method': 'reported', 'equivalent_candidates': ['2023-03-31', 'other']}, 20, 'rows_of_one_window_disagree_in_version_in_force'),
    ('20', {'method': 'reported', 'equivalent_candidates': ['other']}, 20, 'first_quarter_row_not_read_by_the_calculation')])
def test_the_implied_first_quarter_follows_the_cells_own_calculation_or_the_cell_keeps_the_number_filed_with_the_cause(value, calculation, expected, cause):
    rows, c = _implied_fixture(value=value, calculation=calculation)
    out, changes = apply_contract(pl.DataFrame(rows), c); r = first(out)
    assert r['value'] == expected
    if cause is None:
        assert r['formula'] == FIRST_IMPLIED and json.loads(r['calculation_json'])['original_route'] == calculation
    else:
        assert r['formula'] == 'old' and json.loads(r['calculation_json']) == calculation and r['canonical_components'] == ['2023-03-31']
        assert r['calculation_warnings'] == [FIRST_NOT_IMPLIED, FIRST_NOT_IMPLIED + ':' + cause]
        assert not [x for x in changes.to_dicts() if x['variable'] == 'flow_quarter']


def test_a_pair_with_the_implied_value_and_without_its_date_or_values_is_refused():
    for bad in ({'end_date': None}, {'end_date': '2023-03'}, {'implied': 'x'}, {'implied': -21}, {'first_quarter_values': None},
                {'first_quarter_values': {'other': '20'}}, {'first_quarter_values': {'2023-03-31': 20}}, {'first_quarter_values': {'2023-03-31': 'x'}}):
        rows, c = _implied_fixture(**bad)
        with pytest.raises(ValueError):
            apply_contract(pl.DataFrame(rows), c)


def test_the_ttm_names_the_quarter_left_without_proof_only_when_nothing_else_is_missing():
    from marketdata.analytics.advanced_indicators import DVA_DFC_DIVERGENCE, UNPROVED_LINE
    from marketdata.services import accepted_quarters
    assert accepted_quarters.UNPROVED_LINE == UNPROVED_LINE
    causes = {DVA_DFC_DIVERGENCE, UNPROVED_LINE}

    def reasons(**empty):
        rows, contract = fixture()
        for r in rows:
            if r['variable'] == 'flow_quarter' and (why := empty.get('m' + r['reference_date'][5:7])):
                r.update(value=None, value_decimal=None, reasons=sorted(why))
        r = last(apply_contract(pl.DataFrame(rows), contract)[0])
        assert r['value'] is None
        return set(r['reasons'])
    assert reasons(m03=causes) == causes | {'missing_or_restricted_component'}
    assert reasons(m03=causes, m06={'account_period_not_available_at_cutoff'}) == {'missing_or_restricted_component'}


def _late_route(kind):
    if kind == 'break':
        rows, c = _break_fixture({'value': '75', 'reasons': [], 'origins': ['a', 'b', 'c'], 'formula': ACCUMULATED})
    elif kind == 'conflict':
        rows, c = _conflict_fixture()
    else:
        rows, c = _contradicted_fixture(value=60, selected=QUARTER_SUM, quarter_alone='2023-06-30', verdicts=[['2023-10-01', 'quarter_alone_wrong', 'N']])
        _quarter_route(rows, origins=('2023-06-30', 'b'))
    for r in rows:
        r.update(result_available_from=None, result_known_at_observation_cutoff=None)
    return rows, c


@pytest.mark.parametrize('kind', ['break', 'conflict', 'confirmed'])
@pytest.mark.parametrize('own, expected, known', [('2024-02-01', '2024-02-01', False), (None, '2023-11-01', True)])
def test_an_accumulated_route_of_a_cell_completed_later_keeps_the_later_date(kind, own, expected, known):
    # deferred_knowledge computes the routes at the later cutoff: the observation's own is not when they were known
    rows, c = _late_route(kind)
    rows[-3].update(result_available_from=own, result_known_at_observation_cutoff=known if own else None)
    r = last(apply_contract(pl.DataFrame(rows, infer_schema_length=None), c)[0])
    assert r['value'] == 75 and r['formula'].startswith('accumulated_route')
    assert r['result_available_from'] == expected and r['result_known_at_observation_cutoff'] is known


def test_a_quarter_without_a_delivery_date_restricts_the_cell_and_does_not_stop_the_contract():
    rows, c = fixture()
    for r in rows:
        r['result_available_from'] = None
    rows[0].update(knowledge_date=None, result_available_from='2023-03-01')
    assert last(apply_contract(pl.DataFrame(rows, infer_schema_length=None), c)[0])['value'] is None


@pytest.mark.parametrize('override, value',[({'action':'keep_sum'},60),({'action':'proven_value'},71.5),({'action':'empty'},None)])
def test_the_reading_of_a_person_decides_over_the_conflict_between_the_routes(override, value):
    # 25/12/2026: 004448 in 2026-03 (keep_sum) went to the accumulated route, and 022179 in 2014-09 (proven_value) was not taken
    rows,c=_conflict_fixture('accepted_observation_quarters')
    entry=_proven() if override['action']=='proven_value' else {'company_id':'C','consolidated':True,'reference_date':'2023-09-30','proof':'p',**override}
    quarter=c['accepted_quarters']['flows'][0]['quarter']
    c['accepted_quarters']['presentation_break_guard']={'version':'t','rule':'t','quarters':[quarter],'breaks':[],'overrides':[entry]}
    out,_=apply_contract(pl.DataFrame(rows),c);assert last(out)['value']==value
