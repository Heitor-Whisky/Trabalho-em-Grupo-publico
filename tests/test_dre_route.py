"""One twelve-month route for the whole income statement (researcher's decisions of 08/12/2026)."""
import json

import pytest

from marketdata.services import dre_route as dr
from marketdata.services import profit_identity as pi
from marketdata.services.accepted_quarters import PROVEN_ROUTE, accept_key, validate_accepted_settings
from tests.test_profit_identity import END, _row

RULE = {'version': 'teste', 'followers': {'net_income_owners_ttm': 'net_income_total_ttm'}}
ACCOUNTS = dr.DEFAULT['accounts']


def _line(**over):
    """Revenue and EBIT by the quarter sum, the profit lines by the accumulated route; every account has both candidates and closes on both."""
    rows = {'revenue_ttm': _row('revenue_ttm', 1000, 'Q', {'Q': 1000, 'A': 1010}),
            'ebit_ttm': _row('ebit_ttm', 200, 'Q', {'Q': 200, 'A': 210}),
            'profit_before_tax_ttm': _row('profit_before_tax_ttm', 150, 'A', {'Q': 140, 'A': 150}),
            'income_tax_ttm': _row('income_tax_ttm', -50, 'A', {'Q': -45, 'A': -50}),
            'net_income_total_ttm': _row('net_income_total_ttm', 100, 'A', {'Q': 95, 'A': 100}),
            'discontinued_profit_ttm': _row('discontinued_profit_ttm', None, None, {}),
            'net_income_owners_ttm': _row('net_income_owners_ttm', 90, 'A', {'Q': 85, 'A': 90})}
    rows.update(over)
    return rows


def _values(group):
    return {n: group[n]['value'] for n in group}


def test_every_account_takes_the_first_route_of_the_engine_order_valid_for_all():
    group = _line()
    changes = dr.apply('C', END, group, RULE, 'v')
    assert _values(group) == {'revenue_ttm': 1000, 'ebit_ttm': 200, 'profit_before_tax_ttm': 140.0, 'income_tax_ttm': -45.0,
                              'net_income_total_ttm': 95.0, 'discontinued_profit_ttm': None, 'net_income_owners_ttm': 85.0}
    assert sorted(c['variable'] for c in changes) == ['income_tax_ttm', 'net_income_owners_ttm', 'net_income_total_ttm', 'profit_before_tax_ttm']
    tax = group['income_tax_ttm']
    assert tax['formula'] == pi.ROUTE_NAMES['Q'] and tax['component_documents'] == ['doc_Q'] and dr.WARNING in tax['calculation_warnings']
    note = json.loads(tax['calculation_json'])[dr.KEY]
    assert note['decision'] == 'common_route' and note['route'] == 'Q' and note['previous_routes']['income_tax_ttm'] == 'A'
    assert pi.KEY not in json.loads(tax['calculation_json'])
    assert json.loads(group['revenue_ttm']['calculation_json']).get(dr.KEY) is None  # already on the route: untouched


def test_the_order_of_the_routes_is_the_rule_s():
    group = _line()
    dr.apply('C', END, group, {**RULE, 'routes': ['R', 'A', 'Q', 'S']}, 'v')
    assert group['revenue_ttm']['value'] == 1010.0 and group['net_income_total_ttm']['value'] == 100


def test_an_account_without_a_valid_route_is_alone_na_and_does_not_restrict():
    group = _line(revenue_ttm=_row('revenue_ttm', 1000, 'Q', {}))  # published by preference: its candidates all carry a reason
    dr.apply('C', END, group, RULE, 'v')
    assert group['revenue_ttm']['value'] is None and group['revenue_ttm']['reasons'] == [dr.CAUSE_EMPTY]
    assert group['ebit_ttm']['value'] == 200 and group['net_income_total_ttm']['value'] == 95.0
    already_empty = _line(revenue_ttm=_row('revenue_ttm', None, None, {}))
    dr.apply('C', END, already_empty, RULE, 'v')
    assert already_empty['revenue_ttm']['reasons'] == [] and already_empty['net_income_total_ttm']['value'] == 95.0


def test_without_a_common_route_the_accounts_and_the_owners_are_na_with_the_cause():
    group = _line(revenue_ttm=_row('revenue_ttm', 1000, 'Q', {'Q': 1000}), ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}))
    changes = dr.apply('C', END, group, RULE, 'v')
    for name in ACCOUNTS:
        assert group[name]['value'] is None and group[name]['reasons'] == [dr.CAUSE_NO_ROUTE] and group[name]['status'] == 'unavailable'
    assert group['net_income_owners_ttm']['value'] is None and group['net_income_owners_ttm']['reasons'] == [dr.CAUSE_FOLLOWER]
    assert len(changes) == 6
    tried = json.loads(group['ebit_ttm']['calculation_json'])[dr.KEY]['tried']
    assert [t['outcome'] for t in tried] == ['not_valid_for_every_account'] * 4


def test_a_route_that_does_not_close_the_profit_identity_is_not_taken():
    group = _line(income_tax_ttm=_row('income_tax_ttm', -50, 'A', {'Q': 30000, 'A': -50}),
                  revenue_ttm=_row('revenue_ttm', 1010, 'A', {'Q': 1000, 'A': 1010}))
    dr.apply('C', END, group, RULE, 'v')
    note = json.loads(group['ebit_ttm']['calculation_json'])[dr.KEY]
    assert note['route'] == 'A' and [t['outcome'] for t in note['tried']] == ['not_valid_for_every_account', 'does_not_close']
    assert group['ebit_ttm']['value'] == 210.0 and group['income_tax_ttm']['value'] == -50


def test_a_route_no_member_is_on_has_no_documents_and_is_skipped():
    rows = {n: _row(n, v, 'A', {'R': v + 1, 'A': v}) for n, v in (('revenue_ttm', 1000), ('ebit_ttm', 200), ('profit_before_tax_ttm', 150),
                                                                   ('income_tax_ttm', -50), ('net_income_total_ttm', 100))}
    group = _line(**rows)
    assert dr.apply('C', END, group, RULE, 'v') == []
    assert group['revenue_ttm']['value'] == 1000 and group['net_income_owners_ttm']['value'] == 90


def test_the_owners_are_always_on_the_route_of_total_net_income():
    group = _line(net_income_owners_ttm=_row('net_income_owners_ttm', 90, 'A', {'A': 90}))  # no value on the route of the total
    dr.apply('C', END, group, RULE, 'v')
    assert group['net_income_total_ttm']['value'] == 95.0
    assert group['net_income_owners_ttm']['value'] is None and group['net_income_owners_ttm']['reasons'] == [dr.CAUSE_FOLLOWER]
    same = {n: _row(n, v, 'Q', {'Q': v}) for n, v in (('revenue_ttm', 1000), ('ebit_ttm', 200), ('profit_before_tax_ttm', 140),
                                                      ('income_tax_ttm', -45), ('net_income_total_ttm', 95))}
    aligned = _line(**same)  # the line is already on one route: only the owners move
    changes = dr.apply('C', END, aligned, RULE, 'v')
    assert [(c['variable'], c['value']) for c in changes] == [('net_income_owners_ttm', 85.0)]
    assert aligned['net_income_owners_ttm']['component_documents'] == ['doc_Q']


def test_the_discontinued_result_restricts_only_when_it_has_a_route():
    group = _line(discontinued_profit_ttm=_row('discontinued_profit_ttm', 5, 'A', {'A': 5}),
                  net_income_total_ttm=_row('net_income_total_ttm', 105, 'A', {'Q': 95, 'A': 105}))
    dr.apply('C', END, group, RULE, 'v')
    assert json.loads(group['revenue_ttm']['calculation_json'])[dr.KEY]['route'] == 'A' and group['revenue_ttm']['value'] == 1010.0


def test_a_value_a_person_proved_stays_and_does_not_restrict():
    proven = _row('revenue_ttm', 777, None, {'A': 1010}, formula=PROVEN_ROUTE)
    group = _line(revenue_ttm=proven)
    dr.apply('C', END, group, RULE, 'v')
    assert group['revenue_ttm']['value'] == 777 and group['revenue_ttm']['formula'] == PROVEN_ROUTE
    assert group['net_income_total_ttm']['value'] == 95.0


def test_a_proven_value_that_keeps_the_engine_selection_underneath_is_still_fixed_and_lends_no_documents():
    """Conference on the rodada4 trail (08/12/2026): the proven cell keeps the engine's quarter-sum selection; it was read as route Q, six proven
    revenues were erased and 022179 2014-09 passed the documents of the proof to the other accounts."""
    proven = _row('revenue_ttm', 777, 'Q', {}, formula=PROVEN_ROUTE)  # no clean candidate anywhere, selection says Q
    proven['evidence_class'] = 'documented_value_read_by_person'
    assert pi.current_route(proven, END) is None
    group = _line(revenue_ttm=proven)
    dr.apply('C', END, group, RULE, 'v')
    assert group['revenue_ttm']['value'] == 777 and group['revenue_ttm']['reasons'] == []
    assert group['net_income_total_ttm']['value'] == 95.0 and group['net_income_total_ttm']['evidence_class'] == 'class_Q'
    assert json.loads(group['net_income_total_ttm']['calculation_json'])[dr.KEY]['fixed'] == ['revenue_ttm']


def test_the_accepted_quarters_route_needs_no_sibling_and_carries_its_own_documents():
    """014311 2019-06 on the rodada4 trail: every account had only the accepted-quarter candidate and none was on it, so the line became NA."""
    def cell(name, value, selected):
        row = _row(name, value, selected, {selected: value}, accepted=value)
        calculation = json.loads(row['calculation_json'])
        calculation['original_route']['inputs'][0][pi.ENGINE_KEYS[selected]]['reasons'] = ['published_by_preference']
        calculation['accepted_quarters_candidate'].update(cutoff='2022-05-15', version='aq', mode='accepted_series_complete', components=[
            {'canonical_components': ['s1'], 'component_documents': ['d1', 'd2'], 'knowledge_date': '2022-05-10', 'consolidated': True}])
        row['calculation_json'] = json.dumps(calculation)
        return row
    rows = {n: cell(n, v, r) for n, v, r in (('revenue_ttm', 1000, 'Q'), ('ebit_ttm', 200, 'A'), ('profit_before_tax_ttm', 150, 'A'),
                                             ('income_tax_ttm', -50, 'A'), ('net_income_total_ttm', 100, 'A'), ('net_income_owners_ttm', 90, 'A'))}
    group = _line(**rows)
    dr.apply('C', END, group, RULE, 'v')
    for name in ACCOUNTS + ['net_income_owners_ttm']:
        row = group[name]
        assert row['value'] is not None and row['formula'] == pi.ROUTE_NAMES['S'] and row['component_documents'] == ['d1', 'd2']
        assert row['evidence_class'] == 'accepted_vintages_continuity_hypothesis' and row['hypothesis_dependent'] is True
        assert row['result_available_from'] == '2022-05-10' and row['result_known_at_observation_cutoff'] is True
    assert json.loads(group['ebit_ttm']['calculation_json'])[dr.KEY]['route'] == 'S'


def test_a_cell_a_rule_put_on_the_accumulated_route_stays_there_marked_and_does_not_restrict():
    """Rodada4 trail: 151 rows with the revenue on the accumulated route of the presentation break; taking the row with it changed net income in 70."""
    for formula in pi.ACCUMULATED_FORMULAS:
        group = _line(revenue_ttm=_row('revenue_ttm', 1010, 'Q', {'Q': 1000, 'A': 1010}, formula=formula))
        dr.apply('C', END, group, RULE, 'v')
        assert group['revenue_ttm']['value'] == 1010 and group['revenue_ttm']['formula'] == formula
        assert dr.EXCEPTION in group['revenue_ttm']['calculation_warnings']
        assert group['ebit_ttm']['value'] == 200 and group['net_income_total_ttm']['value'] == 95.0
    # the follower of such a leader is on the accumulated route with it
    total = _row('net_income_total_ttm', 100, 'Q', {'Q': 95, 'A': 100}, formula=pi.ACCUMULATED_FORMULAS[0])
    group = _line(net_income_total_ttm=total, net_income_owners_ttm=_row('net_income_owners_ttm', 85, 'Q', {'Q': 85, 'A': 90}))
    dr.apply('C', END, group, RULE, 'v')
    assert group['net_income_total_ttm']['value'] == 100 and group['net_income_owners_ttm']['value'] == 90.0
    assert group['net_income_owners_ttm']['formula'] == pi.ROUTE_NAMES['A']


def test_an_account_can_gain_a_value_on_the_common_route():
    group = _line(ebit_ttm=_row('ebit_ttm', None, None, {'Q': 200}))
    changes = dr.apply('C', END, group, RULE, 'v')
    assert group['ebit_ttm']['value'] == 200.0 and ('ebit_ttm', None) in [(c['variable'], c['previous_value']) for c in changes]


def test_without_the_rule_nothing_changes_and_a_malformed_rule_is_refused():
    group = _line()
    assert dr.apply('C', END, group, None, 'v') == [] and group['net_income_total_ttm']['value'] == 100
    for bad in ({'routes': ['Q', 'X']}, {'accounts': []}, {'followers': {'x': 'not_an_account'}}, {'tolerance_relative': 2}, {'version': ''}):
        with pytest.raises(ValueError):
            dr.validate({'version': 'v', **bad})
    with pytest.raises(ValueError):
        dr.apply('C', END, {k: v for k, v in _line().items() if k != 'ebit_ttm'}, RULE, 'v')


def test_the_accepted_quarter_pass_applies_the_rule_in_place_of_the_profit_identity():
    settings = {'schema_version': 1, 'mode': 'accepted_observation_quarters', 'version': 'aq', 'flows': [
        {'quarter': 'x_quarter', 'ttm': 'x_ttm', 'kind': 'additive_flow'}], 'dre_single_route': RULE,
        'profit_identity_family': {'version': 'teste', 'routes': ['A']}}
    validate_accepted_settings(settings)
    group = {**_line(), 'x_ttm': {'variable': 'x_ttm', 'value': 1, 'reasons': [], 'calculation_json': '{}'}}
    accept_key('C', END, group, lambda d, v: None, settings)
    assert group['net_income_total_ttm']['value'] == 95.0 and pi.KEY not in json.loads(group['net_income_total_ttm']['calculation_json'])
    with pytest.raises(ValueError):
        validate_accepted_settings({**settings, 'dre_single_route': {'version': 'v', 'routes': ['Z']}})


def test_the_registered_rule_is_valid_and_follows_the_decisions():
    from pathlib import Path

    from marketdata.live import update
    rule = dr.validate(json.loads((Path(__file__).parents[1] / update.DRE_ROUTE).read_text('utf8')))
    assert rule['routes'] == ['R', 'Q', 'A', 'S'] and rule['followers']['net_income_owners_ttm'] == 'net_income_total_ttm'
    assert update.DRE_ROUTE in update.CONTRACT_RULES


@pytest.mark.parametrize('own, expected, known', [('2024-08-20', '2024-08-20', False), ('2024-05-15', '2024-05-15', True), (None, '2024-05-15', True)])
def test_an_account_that_changes_route_keeps_its_own_late_date(own, expected, known):
    # its routes were computed at the later cutoff that completed the cell: the donor's date does not cover them
    group = _line()
    for r in group.values():
        r.update(knowledge_date='2024-05-15', result_available_from='2024-05-15', result_known_at_observation_cutoff=True)
    group['income_tax_ttm'].update(result_available_from=own, result_known_at_observation_cutoff=known)
    dr.apply('C', END, group, RULE, 'v')
    tax = group['income_tax_ttm']
    assert tax['value'] == -45.0 and tax['formula'] == pi.ROUTE_NAMES['Q']
    assert tax['result_available_from'] == expected and tax['result_known_at_observation_cutoff'] is known


AGREE = {**RULE, 'agreement': {'version': 'teste', 'tolerance_units': 0, 'tolerance_relative': 0.001}}


def test_the_owners_keep_their_route_when_the_total_is_the_same_on_it():
    def group(total_by_a):
        return _line(net_income_total_ttm=_row('net_income_total_ttm', 95, 'Q', {'Q': 95, 'A': total_by_a}),
                     profit_before_tax_ttm=_row('profit_before_tax_ttm', 140, 'Q', {'Q': 140, 'A': 150}),
                     income_tax_ttm=_row('income_tax_ttm', -45, 'Q', {'Q': -45, 'A': -50}),
                     net_income_owners_ttm=_row('net_income_owners_ttm', 90, 'A', {'A': 90}))
    same = group(95)
    assert dr.apply('C', END, same, AGREE, 'v') == []
    owners = same['net_income_owners_ttm']
    assert owners['value'] == 90 and dr.KEPT in owners['calculation_warnings'] and owners['component_documents'] == ['doc_A']
    for rows, rule in ((group(100), AGREE), (group(95), RULE)):  # the totals differ, or the rule is off
        dr.apply('C', END, rows, rule, 'v')
        assert rows['net_income_owners_ttm']['reasons'] == [dr.CAUSE_FOLLOWER]


def test_without_a_common_route_only_the_accounts_whose_two_routes_agree_stay():
    group = _line(revenue_ttm=_row('revenue_ttm', 1000, 'Q', {'Q': 1000}), ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}),
                  profit_before_tax_ttm=_row('profit_before_tax_ttm', 150, 'A', {'Q': 150, 'A': 150}),
                  income_tax_ttm=_row('income_tax_ttm', -50, 'A', {'Q': -45, 'A': -50}),
                  net_income_total_ttm=_row('net_income_total_ttm', 100, 'A', {'Q': 100, 'A': 100}))
    dr.apply('C', END, group, AGREE, 'v')
    assert group['profit_before_tax_ttm']['value'] == 150 and group['net_income_total_ttm']['value'] == 100
    assert group['net_income_owners_ttm']['value'] == 90
    for name in ('revenue_ttm', 'ebit_ttm', 'income_tax_ttm'):
        assert group[name]['value'] is None and group[name]['reasons'] == [dr.CAUSE_NO_ROUTE]


def test_profit_lines_that_do_not_close_together_do_not_stay_and_quarter_sums_alone_are_not_two_calculations():
    group = _line(revenue_ttm=_row('revenue_ttm', 1000, 'Q', {'Q': 1000}), ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}),
                  profit_before_tax_ttm=_row('profit_before_tax_ttm', 150, 'A', {'Q': 150, 'A': 150}),
                  income_tax_ttm=_row('income_tax_ttm', 90000, 'A', {'Q': 90000, 'A': 90000}),
                  net_income_total_ttm=_row('net_income_total_ttm', 100, 'A', {'Q': 100, 'A': 100}))
    dr.apply('C', END, group, AGREE, 'v')
    assert all(group[n]['value'] is None for n in ACCOUNTS)
    sums = _line(revenue_ttm=_row('revenue_ttm', 1000, 'Q', {'R': 1000, 'Q': 1000}), ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}))
    dr.apply('C', END, sums, AGREE, 'v')
    assert sums['revenue_ttm']['value'] is None


def test_a_malformed_agreement_is_refused():
    with pytest.raises(ValueError):
        dr.validate({**RULE, 'agreement': {'version': 'x'}})


def test_a_cell_a_person_left_empty_stays_empty_and_does_not_restrict():
    # 003182 in 2013-09 and 2014-03 (25/12/2026): the rule gave back the quarter sum the reading of the documents had refused
    revenue = _row('revenue_ttm', None, None, {'Q': 1000})
    revenue['reasons'] = ['accepted_quarters_presentation_break_route_contradicted_by_documents']
    group = _line(revenue_ttm=revenue, ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}))
    dr.apply('C', END, group, RULE, 'v')
    assert group['revenue_ttm']['value'] is None and group['ebit_ttm']['value'] == 210 and group['net_income_total_ttm']['value'] == 100


def test_the_sum_a_person_kept_is_not_moved():
    revenue = _row('revenue_ttm', 1000, 'S', {'A': 1010})
    revenue['calculation_warnings'] = ['accepted_quarters_presentation_break_sum_proven_by_documents']
    group = _line(revenue_ttm=revenue, ebit_ttm=_row('ebit_ttm', 210, 'A', {'A': 210}))
    dr.apply('C', END, group, RULE, 'v')
    assert group['revenue_ttm']['value'] == 1000 and group['ebit_ttm']['value'] == 210



@pytest.mark.parametrize('windows, stays', [({'corrected': 'c', 'undivided': 'u'}, False), ({'corrected': 'c', 'undivided': 'o'}, True), ({'corrected': 'o', 'undivided': 'u'}, True)])
def test_the_owners_do_not_stay_on_a_route_that_mixes_a_corrected_split_with_an_undivided_window(windows, stays):
    # 021636 in 2013-09 (review of PR 247): the total agrees on both routes, but 2012 has the corrected split and its nine months the published one
    def ident(letter):
        return letter * (dr.ID + 5)
    owners = _row('net_income_owners_ttm', 90, 'A', {'A': 90})
    calculation = json.loads(owners['calculation_json'])
    calculation['original_route']['inputs'][0]['accumulated_route']['origins'] = [ident('c'), ident('u')]
    owners['calculation_json'] = json.dumps(calculation)
    group = _line(net_income_total_ttm=_row('net_income_total_ttm', 95, 'Q', {'Q': 95, 'A': 95}), profit_before_tax_ttm=_row('profit_before_tax_ttm', 140, 'Q', {'Q': 140, 'A': 150}),
                  income_tax_ttm=_row('income_tax_ttm', -45, 'Q', {'Q': -45, 'A': -50}), net_income_owners_ttm=owners)
    split = {'C': {name: [ident(letter)[:dr.ID]] for name, letter in windows.items()}}
    dr.apply('C', END, group, {**AGREE, 'agreement': {**AGREE['agreement'], 'owner_split': split}}, 'v')
    assert (group['net_income_owners_ttm']['value'] == 90) is stays
    assert stays or group['net_income_owners_ttm']['reasons'] == [dr.CAUSE_FOLLOWER]


def test_the_owner_split_of_the_rule_is_what_its_table_gives():
    import runpy
    from pathlib import Path
    root = Path(__file__).parents[1]
    table = runpy.run_path(str(root / 'versionado/audits/rota_dre_acordo_20261225/gerar_divisao.py'))['divisao']()
    rule = json.loads((root / 'versionado/live/rota_dre.json').read_text('utf8'))
    assert rule['agreement']['owner_split'] == table and dr.validate(rule)
    with pytest.raises(ValueError):
        dr.validate({**AGREE, 'agreement': {**AGREE['agreement'], 'owner_split': {'C': {'corrected': ['x'], 'undivided': []}}}})
