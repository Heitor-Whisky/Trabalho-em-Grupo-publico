"""One route for the four profit TTMs (A3 of the stress battery of 08/12/2026): the researcher's rule of 08/12/2026."""
import json

import pytest

from marketdata.services import profit_identity as pi
from marketdata.services.accepted_quarters import accept_key, validate_accepted_settings

END = '2022-03-31'
TERMS = pi.DEFAULT['terms']
RULE = {'version': 'teste'}


def _route(value):
    return {'value': None if value is None else str(value), 'reasons': [] if value is not None else ['account_period_not_available_at_cutoff'],
            'origins': [f'o{value}'] if value is not None else []}


def _row(variable, value, selected, routes, accepted=None, formula=None):
    """A TTM cell as the accepted-quarter pass leaves it: the engine selection under original_route, the candidate of the accepted quarters."""
    selection = {'period_start': '2021-04-01', 'period_end': END, 'selected_route': pi.ROUTE_NAMES.get(selected),
                 'reported_route': _route(routes.get('R')), 'accumulated_route': _route(routes.get('A')), 'quarter_sum_route': _route(routes.get('Q'))}
    calculation = {'method': 'accepted_quarters_route_selection', 'original_route': {'method': 'mapped:x', 'inputs': [selection]}}
    if accepted is not None:
        calculation['accepted_quarters_candidate'] = {'value_decimal': str(accepted), 'blockers': [], 'components': [{'canonical_components': ['s1']}]}
    return {'variable': variable, 'value': value, 'value_decimal': None if value is None else str(value), 'reasons': [], 'status': 'available',
            'formula': formula or pi.ROUTE_NAMES.get(selected), 'calculation_json': json.dumps(calculation), 'component_documents': [f'doc_{selected}'],
            'evidence_class': f'class_{selected}', 'calculation_warnings': []}


def _estrela(tax_accumulated=-4729):
    """Estrela 1T22: net income and profit before tax by the accumulated route, income tax summed from accepted quarters."""
    return {'net_income_total_ttm': _row('net_income_total_ttm', -9682, 'A', {'A': -9682, 'Q': -9681}, accepted=-9681),
            'profit_before_tax_ttm': _row('profit_before_tax_ttm', -4953, 'A', {'A': -4953}),
            'income_tax_ttm': _row('income_tax_ttm', 22659, 'S', {'A': tax_accumulated, 'Q': 22659}, accepted=22659, formula=pi.ROUTE_NAMES['S']),
            'discontinued_profit_ttm': _row('discontinued_profit_ttm', 0, 'A', {'A': 0, 'Q': 0}, accepted=0)}


def test_the_four_take_the_first_route_that_closes_and_the_documents_of_a_sibling_on_it():
    group = _estrela()
    changes = pi.apply('C', END, group, RULE, 'v')
    assert [(c['variable'], c['previous_value'], c['value']) for c in changes] == [('income_tax_ttm', 22659, -4729.0)]
    tax = group['income_tax_ttm']
    assert tax['formula'] == pi.ROUTE_NAMES['A'] and tax['component_documents'] == ['doc_A'] and tax['evidence_class'] == 'class_A'
    assert tax['canonical_components'] == ['o-4729'] and pi.WARNING in tax['calculation_warnings']
    note = json.loads(tax['calculation_json'])[pi.KEY]
    assert note['decision'] == 'common_route' and note['route'] == 'A' and note['tried'] == [{'route': 'R', 'outcome': 'not_valid_for_every_term'}]
    assert group['net_income_total_ttm']['value'] == -9682  # already on the route: untouched


def test_without_a_common_route_that_closes_the_four_and_the_owners_are_na_with_the_cause():
    group = _estrela(tax_accumulated=10_000)
    group['net_income_owners_ttm'] = _row('net_income_owners_ttm', -9000, 'A', {'A': -9000})
    changes = pi.apply('C', END, group, RULE, 'v')
    assert sorted(c['variable'] for c in changes) == sorted(TERMS + ['net_income_owners_ttm'])
    for name in TERMS + ['net_income_owners_ttm']:
        assert group[name]['value'] is None and pi.CAUSE in group[name]['reasons'] and group[name]['status'] == 'unavailable'
    tried = json.loads(group['income_tax_ttm']['calculation_json'])[pi.KEY]['tried']
    assert [t['outcome'] for t in tried] == ['not_valid_for_every_term', 'does_not_close', 'not_valid_for_every_term', 'not_valid_for_every_term']


def test_a_route_no_member_is_on_has_no_documents_and_is_skipped():
    group = _estrela()
    for name in ('net_income_total_ttm', 'profit_before_tax_ttm', 'discontinued_profit_ttm'):
        calculation = json.loads(group[name]['calculation_json'])
        calculation['original_route']['inputs'][0]['selected_route'] = pi.ROUTE_NAMES['R']
        group[name]['calculation_json'] = json.dumps(calculation)
    pi.apply('C', END, group, RULE, 'v')
    assert group['income_tax_ttm']['value'] is None
    assert {'route': 'A', 'outcome': 'no_member_on_route_documents_unknown'} in json.loads(group['income_tax_ttm']['calculation_json'])[pi.KEY]['tried']


def test_rows_that_close_or_lack_a_term_and_contracts_without_the_key_are_untouched():
    group = _estrela()
    group['income_tax_ttm'].update(value=-4729, value_decimal='-4729')
    assert pi.apply('C', END, group, RULE, 'v') == []
    group = _estrela()
    group['profit_before_tax_ttm'].update(value=None, value_decimal=None)
    assert pi.apply('C', END, group, RULE, 'v') == []
    group = _estrela()
    assert pi.apply('C', END, group, None, 'v') == [] and group['income_tax_ttm']['value'] == 22659
    rounding = _estrela()
    rounding['income_tax_ttm'].update(value=-4729 + 3000, value_decimal=str(-4729 + 3000))  # under the four units of the thousand scale
    assert pi.apply('C', END, rounding, RULE, 'v') == []


@pytest.mark.parametrize('bad', [{'routes': ['A', 'X']}, {'terms': TERMS[:3]}, {'tolerance_relative': 1.5}, {}])
def test_a_malformed_rule_is_refused(bad):
    with pytest.raises(ValueError):
        pi.validate({'version': 'v', **bad} if bad else {'version': ''})


def test_the_accepted_quarter_pass_applies_the_rule_behind_its_key():
    settings = {'schema_version': 1, 'mode': 'accepted_observation_quarters', 'version': 'aq', 'flows': [
        {'quarter': 'x_quarter', 'ttm': 'x_ttm', 'kind': 'additive_flow'}], 'profit_identity_family': {'version': 'teste', 'followers': []}}
    validate_accepted_settings(settings)
    group = {**_estrela(), 'x_ttm': {'variable': 'x_ttm', 'value': 1, 'reasons': [], 'calculation_json': '{}'}}
    changes = accept_key('C', END, group, lambda d, v: None, settings)
    assert [c['variable'] for c in changes] == ['income_tax_ttm'] and group['income_tax_ttm']['value'] == -4729.0
    with pytest.raises(ValueError):
        validate_accepted_settings({**settings, 'profit_identity_family': {'version': 'v', 'routes': ['Z']}})


def test_a_value_of_the_conflict_rule_counts_as_the_accumulated_route_and_its_sum_is_not_a_candidate():
    row = _row('income_tax_ttm', -4729, 'Q', {'A': -4729, 'Q': 22659}, accepted=22659,
               formula='accumulated_route_preferred_over_disagreeing_quarter_sum')
    calculation = json.loads(row['calculation_json'])
    calculation['accepted_quarters_candidate']['decision'] = 'route_conflict_accumulated_route'
    row['calculation_json'] = json.dumps(calculation)
    assert pi.current_route(row, END) == 'A' and 'S' not in pi.candidates(row, END)
