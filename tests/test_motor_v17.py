"""Plan v17, phase 1, accounting engine: each behaviour behind a new key, off by default, with the shape of the audited case."""
import hashlib
import json
from copy import deepcopy
from decimal import Decimal
from types import SimpleNamespace

import polars as pl
import pytest

from marketdata.analytics.comparability_policy import ComparabilityPolicy, DEFAULT
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.normalized_dimensions import declared_scale_suspects, normalize_dimension_rows
from marketdata.analytics.precision import configured_comparison_bound
from marketdata.analytics.scope_policy import ScopePolicy
from marketdata.services import accounting_controls, gap_diagnostics as gd, reintegrate_panel
from marketdata.services.accepted_quarters import validate_accepted_settings
from marketdata.services.accounting_controls import (AccountingControls, ZERO_WINDOW_RULE_PREFIX, zero_consolidated_windows,
                                                     zero_window_rule)
from marketdata.services.analytical_contract import apply_contract
from marketdata.services.quarterly_research import QuarterlyResearch
from tests.test_accepted_quarters import fixture, last
from tests.test_knowledge_quarters import M, docs, row
from tests.test_v14_policy_keys import RULES, marked_rows, run as prior_year_run

CONTINUITY = dict(DEFAULT, id='B', version='test', mode='continuity_hypothesis')
EVIDENCE = dict(source_url='https://example.org/doc', source_sha256='a' * 64, source_location='dados abertos', evidence_available_date='2022-05-10',
                review_date='2026-10-30')


# Item 1: mechanical zero windows (D4, D11)

def block(document, statement, start, end, order, consolidated, values, **kw):
    return [dict(canonical_id=hashlib.sha256(f'{document}|{statement}|{start}|{end}|{consolidated}|{code}'.encode()).hexdigest(), company_id='C', document_id=document, statement_type=statement,
                 account_code=code, consolidated=consolidated, start_date=start, end_date=end, exercise_order=order, analytic_value=Decimal(value),
                 quality_status='available', currency='REAL', scale='MIL', filing_version=1, equity_column=None, **kw) for code, value in values.items()]


def armac():
    """ITR 1T22: the 3M21 consolidated comparative is zero, except for a diluted earnings per share line."""
    current = [*block('114649', 'DRE', '2022-01-01', '2022-03-31', 'ÚLTIMO', True, {'3.01': 195416000}),
               *block('114649', 'DRE', '2022-01-01', '2022-03-31', 'ÚLTIMO', False, {'3.01': 150000000})]
    return current + [*block('114649', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0, '3.11': 0, '3.99.02.01': 80}),
                      *block('114649', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', False, {'3.01': 51755000, '3.11': 7000000}),
                      *block('114649', 'DFC_MI', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'6.01': 0}),
                      *block('114649', 'DFC_MI', '2021-01-01', '2021-03-31', 'PENÚLTIMO', False, {'6.01': -106218000})]


def test_zero_window_ignores_per_share_lines_and_covers_every_statement_of_the_comparative():
    found = zero_consolidated_windows(armac())
    assert [(w['statement_type'], w['start_date'], w['end_date'], w['exercise_order']) for w in found] == [
        ('DFC_MI', '2021-01-01', '2021-03-31', 'PENÚLTIMO'), ('DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO')]
    assert sorted(r['account_code'] for r in found[1]['rule_rows']) == ['3.01', '3.11']
    assert found[1]['live_statements'] == []


def test_zero_balance_in_the_current_column_with_a_live_dre_in_the_same_document():
    """Rio Paranapanema, DFP 2023: BPA and BPP consolidated zero, DRE consolidated valid."""
    rows = [*block('134350', 'BPA', None, '2023-12-31', 'ÚLTIMO', True, {'1': 0, '1.01': 0}), *block('134350', 'BPA', None, '2023-12-31', 'ÚLTIMO', False, {'1': 3100000, '1.01': 100}),
            *block('134350', 'BPP', None, '2023-12-31', 'ÚLTIMO', True, {'2': 0}), *block('134350', 'BPP', None, '2023-12-31', 'ÚLTIMO', False, {'2': 3100000}),
            *block('134350', 'DRE', '2023-01-01', '2023-12-31', 'ÚLTIMO', True, {'3.01': 1391900000}), *block('134350', 'DRE', '2023-01-01', '2023-12-31', 'ÚLTIMO', False, {'3.01': 1300000000})]
    found = zero_consolidated_windows(rows)
    assert [(w['statement_type'], w['start_date']) for w in found] == [('BPA', None), ('BPP', None)]
    assert found[0]['live_statements'] == ['DRE'] and len(found[0]['rule_rows']) == 2


def test_zero_window_needs_a_live_individual_and_no_consolidated_elsewhere():
    zero = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0})
    live = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', False, {'3.01': 10})
    assert zero_consolidated_windows(zero + block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', False, {'3.01': 0})) == []
    assert zero_consolidated_windows(zero) == []
    other = block('E', 'DRE', '2021-01-01', '2021-03-31', 'ÚLTIMO', True, {'3.01': 9})
    assert zero_consolidated_windows(zero + live, other) == []
    assert zero_consolidated_windows(zero + live + other) == []
    # Another window or another scope of the other document proves nothing about this one.
    unrelated = block('E', 'DRE', '2021-01-01', '2021-06-30', 'ÚLTIMO', True, {'3.01': 9}) + block('E', 'DRE', '2021-01-01', '2021-03-31', 'ÚLTIMO', False, {'3.01': 9})
    assert len(zero_consolidated_windows(zero + live, unrelated)) == 1


def test_zero_window_leaves_a_block_with_a_null_or_a_value_out_and_skips_ruled_rows():
    individual = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', False, {'3.01': 10})
    nulls = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0})
    nulls[0]['analytic_value'] = None
    assert zero_consolidated_windows(nulls + individual) == []
    assert zero_consolidated_windows(block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0, '3.02': 1}) + individual) == []
    rows = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0, '3.02': 0}) + individual
    ruled = rows[0]['canonical_id']
    window = zero_consolidated_windows(rows, ruled={ruled})[0]
    assert [r['account_code'] for r in window['rule_rows']] == ['3.02'] and window['already_ruled'] == [ruled]
    catalog = {'rules': [dict(zero_window_rule(rows[0], EVIDENCE), rule_id='OTHER')] + [zero_window_rule(r, EVIDENCE) for r in window['rule_rows']]}
    controlled = AccountingControls(catalog, {'mechanical_zero_windows': {'version': 'v17'}}).transform(controls_source(rows))['accounts']
    assert 'correction_rule_conflict' not in controlled['quality_status'].to_list()
    restricted = block('D', 'DRE', '2021-01-01', '2021-03-31', 'PENÚLTIMO', True, {'3.01': 0, '3.02': 0}) + individual
    restricted[0]['quality_status'] = 'documentary_restriction'  # a rule on it would be a precondition conflict
    assert [r['account_code'] for r in zero_consolidated_windows(restricted)[0]['rule_rows']] == ['3.02']


def controls_source(rows):
    return pl.DataFrame([r | {'document_type': 'ITR', 'reference_date': '2022-03-31', 'filing_date': '2022-05-10', 'account_name': 'x',
                              'value_original_canonical': r['analytic_value']} for r in rows], infer_schema_length=None)


def zero_catalog(rows):
    return {'rules': [zero_window_rule(r, EVIDENCE) for w in zero_consolidated_windows(rows) for r in w['rule_rows']]}


def test_zero_window_rule_is_a_valid_rule_that_counts_only_with_the_key():
    rows = armac()
    catalog = zero_catalog(rows)
    assert all(r['rule_id'].startswith(ZERO_WINDOW_RULE_PREFIX) for r in catalog['rules'])
    source = controls_source(rows)
    on = AccountingControls(catalog, {'mechanical_zero_windows': {'version': 'v17'}}).transform(source)
    marked = on['accounts'].filter(pl.col('quality_status') == 'documented_window_not_reported')
    assert sorted(marked['account_code'].to_list()) == ['3.01', '3.11', '6.01'] and marked['analytic_value'].null_count() == 3
    assert on['accounts'].filter(pl.col('account_code') == '3.99.02.01')['analytic_value'].item() == 80
    off, plain = AccountingControls(catalog).transform(source), AccountingControls().transform(source)
    assert off['accounts'].sort('canonical_id').equals(plain['accounts'].sort('canonical_id')) and off['corrections'].height == 0
    with pytest.raises(ValueError):
        AccountingControls(catalog, {'mechanical_zero_windows': True})
    # Without the key a catalog is still validated: the service is what checks a new catalog.
    broken = deepcopy(catalog)
    del broken['rules'][0]['source_sha256']
    with pytest.raises(ValueError):
        AccountingControls(broken)


def ttm_rows():
    """The DFP 2021 and the ITR 1T22, whose 1T21 comparative is zero: the accumulated route would cover 15 months."""
    def r(end, start, value, ref, receipt, order, consolidated=True):
        return row(end, start, value, receipt, ref=ref, exercise_order=order, consolidated=consolidated, canonical_id=f'{ref}|{start}|{end}|{consolidated}',
                   value_original_canonical=Decimal(value), equity_column=None, account_code='x', document_id=ref, filing_version=1)
    return [r('2021-12-31', '2021-01-01', 100, '2021-12-31', '2022-03-01', 'ÚLTIMO'), r('2021-12-31', '2021-01-01', 90, '2021-12-31', '2022-03-01', 'ÚLTIMO', False),
            r('2022-03-31', '2022-01-01', 30, '2022-03-31', '2022-05-10', 'ÚLTIMO'), r('2022-03-31', '2022-01-01', 28, '2022-03-31', '2022-05-10', 'ÚLTIMO', False),
            r('2021-03-31', '2021-01-01', 0, '2022-03-31', '2022-05-10', 'PENÚLTIMO'), r('2021-03-31', '2021-01-01', 25, '2022-03-31', '2022-05-10', 'PENÚLTIMO', False)]


def accumulated(rows):
    d = docs(rows)
    return KnowledgeQuarters(rows, d, d[-1], comparability_policy=ComparabilityPolicy(CONTINUITY)).ttm_accumulated(M, '2022-03-31')


def test_the_rule_takes_the_zero_window_out_of_the_accumulated_route():
    rows = ttm_rows()
    assert accumulated(rows).calculation['component_values'][2] == '0'  # the D4 defect
    catalog = {'rules': [zero_window_rule(r, EVIDENCE) for w in zero_consolidated_windows(rows) for r in w['rule_rows']]}
    assert len(catalog['rules']) == 1
    treated = AccountingControls(catalog, {'mechanical_zero_windows': {'version': 'v17'}}).transform(pl.DataFrame(rows, infer_schema_length=None))['accounts'].to_dicts()
    cell = accumulated(treated)
    assert cell.value is None and 'documented_window_not_reported' in cell.reasons
    assert cell.calculation['component_values'][2] is None


def test_the_new_prefix_keeps_the_v14_individual_balance_on():
    rule_id = ZERO_WINDOW_RULE_PREFIX + '134350_abc'
    assert prior_year_run('individual_hypothesis', marked_rows(rule_id), prior_year_balance_zero_comparative_rules=RULES) is None
    prior, average = prior_year_run('individual_hypothesis', marked_rows(rule_id), prior_year_balance_zero_comparative_rules=RULES + [ZERO_WINDOW_RULE_PREFIX])
    assert prior.value == 400 and average.value == 500


# Item 2: equivalence entry on a later version (D12)

CASES = {'64774': ('BR_CVM_011592', 'DFP', '2016-12-31', 4, '2017-05-05', '63891', 3, '2017-03-30'),
         '77086': ('BR_CVM_022691', 'ITR', '2018-03-31', 2, '2018-08-13', '73882', 1, '2018-05-07'),
         '38137': ('BR_CVM_022780', 'ITR', '2013-09-30', 2, '2014-05-22', '32655', 1, '2013-11-12'),
         '99878': ('BR_CVM_025372', 'DFP', '2019-12-31', 3, '2021-02-02', '99174', 2, '2020-12-13')}


def inventory_of_the_cases():
    out = []
    for doc, (company, kind, ref, version, filed, first, first_version, first_filed) in CASES.items():
        for d, v, f in ((doc, version, filed), (first, first_version, first_filed)):
            out.append(dict(document_key=f'{company}|{kind}|{ref}|{v}|{d}', company_id=company, document_type=kind, reference_date=ref, filing_version=v,
                            filing_date=f, has_original=True))
    return out


def entries(keys):
    window = dict(exercise_order='PENÚLTIMO', start_date='2015-01-01', end_date='2015-12-31', statements='DRE:7')
    return ScopePolicy({'schema_version': 1, 'version': 'v', 'mode': 'individual_if_no_consolidated_at_period', 'operand_level_individual_equivalent': [
        dict(document_key=k, company_id=k.split('|')[0], evidence_available_date='2013-01-01', equivalence='equivalente', restricted_windows=[window]) for k in keys]})


def test_alert_for_the_four_entries_on_a_later_version_and_none_on_the_pinned_one():
    documents = inventory_of_the_cases()
    observations = QuarterlyResearch.observations(documents)
    later = [d['document_key'] for d in documents if d['document_key'].split('|')[-1] in CASES]
    pinned = [d['document_key'] for d in documents if d['document_key'] not in later]
    alerts = entries(later + pinned).later_version_alerts(documents, observations)
    assert sorted(a['document_key'] for a in alerts) == sorted(later)
    locamerica = next(a for a in alerts if '77086' in a['document_key'])
    assert locamerica['observation_document'].endswith('|73882') and (locamerica['entry_filing_version'], locamerica['observation_filing_version']) == (2, 1)
    assert entries(pinned).later_version_alerts(documents, observations) == []


def test_alert_at_the_load_of_the_policy_is_printed_and_needs_the_inventory(tmp_path, capsys):
    documents = inventory_of_the_cases()
    path = tmp_path / 'documents.parquet'
    pl.DataFrame(documents).write_parquet(path)
    later = [d['document_key'] for d in documents if d['document_key'].split('|')[-1] in CASES]
    stub = SimpleNamespace(cfg={'documents': str(path)}, scope_policy=entries(later), observations=QuarterlyResearch.observations)
    assert len(QuarterlyResearch.check_scope_versions(stub)) == 4
    assert capsys.readouterr().out.count('operand_equivalent_on_later_version') == 4
    assert QuarterlyResearch.check_scope_versions(SimpleNamespace(cfg={}, scope_policy=entries(later), observations=QuarterlyResearch.observations)) == []
    assert QuarterlyResearch.check_scope_versions(SimpleNamespace(cfg={'documents': str(path)}, scope_policy=None)) == []


# Items 3 and 4: accepted quarters

def guard(*methods, company='C', consolidated=True):
    dates = ['2022-12-31', '2023-03-31', '2023-06-30', '2023-09-30']
    return dict(version='v17', exclude=[dict(company_id=company, consolidated=consolidated)], origin_methods=dict(zip(dates, methods)))


def accepted(guard_key=None, mode=None, target_calculation=None, **settings):
    rows, contract = fixture()
    if mode:
        contract['accepted_quarters']['mode'] = mode
    if guard_key:
        contract['accepted_quarters']['dfc_method_guard'] = guard_key
    contract['accepted_quarters'] |= settings
    if target_calculation is not None:
        rows[-3]['calculation_json'] = json.dumps(target_calculation)
    return last(apply_contract(pl.DataFrame(rows), contract)[0])


def test_sum_blocked_when_parts_read_both_methods_in_an_excluded_scope():
    """RJ Capital 2013-03-31: three DFC_MD quarters and a DFC_MI one, in the individual scope excluded from the invariance."""
    assert accepted()['value'] == 60
    blocked = accepted(guard('DFC_MD', 'DFC_MD', 'DFC_MD', 'DFC_MI'))
    assert blocked['value'] is None
    assert 'accepted_quarters_dfc_methods_differ_in_excluded_scope' in json.loads(blocked['calculation_json'])['accepted_quarters_candidate']['blockers']
    assert accepted(guard('DFC_MD', 'DFC_MD', 'DFC_MD', 'DFC_MI'), mode='accepted_series_complete')['value'] is None


def test_sum_kept_outside_the_excluded_scope_or_with_one_method():
    """Energisa: the excluded scope is the individual one, the sums are consolidated."""
    assert accepted(guard('DFC_MI', 'DFC_MD', 'DFC_MI', 'DFC_MI', consolidated=False))['value'] == 60
    assert accepted(guard('DFC_MI', 'DFC_MD', 'DFC_MI', 'DFC_MI', company='OTHER'))['value'] == 60
    assert accepted(guard('DFC_MD', 'DFC_MD', 'DFC_MD', 'DFC_MD'))['value'] == 60
    # Another flow has no origin in the map.
    assert accepted(dict(version='v17', exclude=[dict(company_id='C', consolidated=True)], origin_methods={}))['value'] == 60


@pytest.mark.parametrize('settings', [{'dfc_method_guard': {'exclude': [], 'origin_methods': {}}}, {'dfc_method_guard': {'version': 'v'}},
                                      {'dfc_method_guard': {'version': 'v', 'exclude': [], 'origin_methods': {'a': 'DRE'}}}, {'basis_status_evidence': True}])
def test_new_accepted_keys_are_validated(settings):
    with pytest.raises(ValueError):
        validate_accepted_settings(fixture()[1]['accepted_quarters'] | settings)


@pytest.mark.parametrize('status', ['conflicting_overlapping_periods', 'incompatible_dimensions'])
def test_real_basis_statuses_are_hard_evidence_with_the_key(status):
    nested = {'quarter_sum_route': {'calculation': {'accounting_basis': {'status': status, 'compatibility': 'incompatible'}}}}
    assert accepted(target_calculation=nested)['value'] == 60
    on = {'basis_status_evidence': {'version': 'v17'}}
    restricted = accepted(target_calculation=nested, **on)
    assert restricted['value'] is None
    assert 'existing_ttm_scope_or_conflict_requires_resolution' in json.loads(restricted['calculation_json'])['accepted_quarters_candidate']['blockers']
    assert accepted(target_calculation=nested, mode='accepted_series_complete', **on)['value'] == 60
    assert accepted(target_calculation={'accounting_basis': {'status': 'missing_exact_period_bridge'}}, **on)['value'] == 60


# Item 5: analytical scale in the tolerances

def scale_case(raw, analytical):
    row_ = dict(canonical_id='a', filing_date='2022-01-01', currency='REAL', quality_status='available', scale=raw, analytical_scale=analytical,
                company_id='C', consolidated=True)
    return [SimpleNamespace(value=Decimal(10), origins={'a'})], [row_]


ALLOWANCE = dict(mode='source_scale_absolute', version='v', source_units=4)


@pytest.mark.parametrize('raw,analytical,before,after', [('UNIDADE', 'MIL', 4, 4000), ('MIL', 'UNIDADE', 4000, 4)])
def test_comparison_allowance_reads_the_analytical_scale_only_with_the_key(raw, analytical, before, after):
    cells, rows = scale_case(raw, analytical)
    assert configured_comparison_bound(cells, {}, '2023-01-01', rows, ALLOWANCE)[0] == before
    assert configured_comparison_bound(cells, {}, '2023-01-01', rows, ALLOWANCE | {'use_analytical_scale': True})[0] == after


def test_analytical_scale_key_falls_back_to_the_raw_scale():
    cells, rows = scale_case('MIL', None)
    assert configured_comparison_bound(cells, {}, '2023-01-01', rows, ALLOWANCE | {'use_analytical_scale': True})[0] == 4000


def relative_bound(raw, analytical, **key):
    tolerance = dict(version='v', fraction='0.01', max_source_units=2) | key
    engine = SimpleNamespace(comparability_policy=SimpleNamespace(settings={'route_relative_tolerance': tolerance}),
                             history_by_origin={'a': dict(scale=raw, analytical_scale=analytical)})
    cells = [Cell(Decimal(1000000), origins={'a'}), Cell(Decimal(1000000), origins={'a'})]
    return KnowledgeQuarters.relative_route_acceptance(engine, cells, Decimal(0))['units_bound']


def test_relative_tolerance_reads_the_analytical_scale_only_with_the_key():
    assert relative_bound('UNIDADE', 'MIL') == '2'
    assert relative_bound('UNIDADE', 'MIL', use_analytical_scale=True) == '2000'
    assert relative_bound('MIL', 'UNIDADE', use_analytical_scale=True) == '2'


def test_analytical_scale_key_is_validated():
    for name in ('comparison_allowance', 'route_relative_tolerance'):
        with pytest.raises(ValueError):
            ComparabilityPolicy(dict(DEFAULT) | {name: dict(ALLOWANCE, fraction='0.01', use_analytical_scale='sim')})


# Item 6: declared scale contradicted (D14)

ASSETS = {'variable': 'assets', 'kind': 'stock', 'statements': ['BPA'], 'code': '1.01', 'names': ['Defined total']}
ACCOUNTS = [('BPA', '1.01'), ('BPA', '1.02'), ('BPP', '2.01'), ('BPP', '2.03')]
GUARD = {'declared_scale_guard': {'version': 'v17'}}


def balance_document(ref, receipt, value, comparative_end, comparative, scale='MIL', accounts=ACCOUNTS, **kw):
    """Balances of one document, current and comparative columns, printed in ``scale``: the analytical value is the print times the declared scale."""
    unit = Decimal(1000) if scale == 'MIL' else Decimal(1)
    def r(end, amount, statement, code, order):
        return row(end, None, amount * unit, receipt, ref=ref, statement_type=statement, account_code=code, scale=scale, exercise_order=order, analytic_unit='BRL',
                   value_original_canonical=Decimal(amount), canonical_id=f'{ref}|{end}|{code}', **kw)
    return [r(end, amount, statement, code, order) for statement, code in accounts
            for end, amount, order in ((ref, value, 'ÚLTIMO'), (comparative_end, comparative, 'PENÚLTIMO'))]


def springer():
    """DFP 2019 in MIL, the ITR 1T20 declared in UNIDADE with the same printed figures, the ITR 2T20 in MIL again."""
    return (balance_document('2019-09-30', '2019-11-14', 42348, '2018-12-31', 42790) + balance_document('2019-12-31', '2020-03-30', 37102, '2018-12-31', 42790)
            + balance_document('2020-03-31', '2020-06-29', 32852, '2019-12-31', 37102, scale='UNIDADE')
            + balance_document('2020-06-30', '2020-08-18', 23251, '2019-12-31', 37102))


def stock(rows, end, settings=GUARD):
    d = docs(rows)
    obs = next(x for x in d if x['reference_date'] == end)
    return KnowledgeQuarters(rows, d, obs, comparability_policy=ComparabilityPolicy(dict(DEFAULT) | settings)).quarter(ASSETS, end)


def test_contradicted_scale_blocks_the_whole_document_with_the_key():
    rows = springer()
    assert stock(rows, '2020-03-31', {}).value == 32852  # 1000x low, as in the panel
    cell = stock(rows, '2020-03-31')
    assert cell.value is None and cell.reasons == {'declared_scale_contradicted'}
    evidence = cell.calculation['declared_scale_contradiction'][0]
    assert evidence['declared_scale'] == 'UNIDADE' and {e['document'][:10] for e in evidence['contradicted_by']} == {'2019-12-31'}
    assert stock(rows, '2020-06-30').value == 23251000 and stock(rows, '2019-12-31').value == 37102000


def test_contradicted_document_is_blocked_after_the_next_document_too():
    rows = springer()
    d = docs(rows)
    obs = next(x for x in d if x['reference_date'] == '2020-06-30')
    engine = KnowledgeQuarters(rows, d, obs, comparability_policy=ComparabilityPolicy(dict(DEFAULT) | GUARD))
    assert engine.quarter(ASSETS, '2020-03-31').reasons == {'declared_scale_contradicted'}


def igb():
    """A run of documents in UNIDADE before those in MIL; the filing dates are the real ones: 3T11 and DFP 2011 came after the ITRs of 2012."""
    return (balance_document('2010-12-31', '2011-04-27', 135182, '2009-12-31', 106417, scale='UNIDADE')
            + balance_document('2011-03-31', '2011-06-15', 134374, '2010-12-31', 135182, scale='UNIDADE')
            + balance_document('2011-06-30', '2011-08-03', 132918, '2010-12-31', 135182, scale='UNIDADE')
            + balance_document('2012-03-31', '2012-08-15', 813469, '2011-03-31', 134374)
            + balance_document('2012-06-30', '2012-08-28', 828766, '2011-06-30', 132918)
            + balance_document('2011-09-30', '2013-08-02', 128510, '2010-12-31', 135182)
            + balance_document('2011-12-31', '2013-11-26', 804367, '2010-12-31', 135182))


def test_guard_is_point_in_time():
    rows = igb()
    assert stock(rows, '2011-03-31').value == 134374 and stock(rows, '2011-06-30').value == 132918  # no document in MIL known yet: a factor rule corrects these


def test_guard_takes_the_label_with_fewer_periods_and_can_hit_the_right_side():
    rows = igb()
    # One or two periods in MIL against three in UNIDADE: the right documents are the ones blocked, as NA, until a factor rule removes the contradiction.
    assert stock(rows, '2012-03-31').reasons == {'declared_scale_contradicted'} and stock(rows, '2012-06-30').reasons == {'declared_scale_contradicted'}
    assert stock(rows, '2011-09-30').reasons == {'declared_scale_contradicted'}  # three against three: both sides
    d = docs(rows)
    obs = next(x for x in d if x['reference_date'] == '2011-12-31')
    engine = KnowledgeQuarters(rows, d, obs, comparability_policy=ComparabilityPolicy(dict(DEFAULT) | GUARD))
    assert engine.quarter(ASSETS, '2011-12-31').value == 804367000
    assert {r['quality_status'] for r in engine.history if r['scale'] == 'UNIDADE'} == {'declared_scale_contradicted'}
    assert {r['quality_status'] for r in engine.history if r['scale'] == 'MIL'} == {'available'}
    corrected = deepcopy(rows)
    for r in corrected:
        if r['scale'] == 'UNIDADE':
            r.update(analytic_value=r['analytic_value'] * 1000, analytical_scale='MIL', applied_rule_ids=['SCALE-x'])
    assert stock(corrected, '2012-03-31').value == 813469000


def test_guard_spares_a_corrected_document_a_true_scale_change_and_thin_support():
    corrected = deepcopy(springer())
    for r in corrected:
        if r['scale'] == 'UNIDADE':
            r.update(analytic_value=r['analytic_value'] * 1000, analytical_scale='MIL', applied_rule_ids=['SCALE-V4-x'])
    assert stock(corrected, '2020-03-31').value == 32852000
    # Same figures after the conversion: a change of print scale, not an error.
    true_change = (balance_document('2019-12-31', '2020-03-30', 37102, '2018-12-31', 42790)
                   + balance_document('2020-03-31', '2020-06-29', 32852000, '2019-12-31', 37102000, scale='UNIDADE'))
    assert stock(true_change, '2020-03-31').value == 32852000
    assert declared_scale_suspects(springer(), {'min_accounts': 5}) == {}
    assert set(declared_scale_suspects(springer())) == {next(r['document_key'] for r in springer() if r['scale'] == 'UNIDADE')}


def test_totals_and_children_do_not_count_as_independent_accounts():
    parents = [('BPA', '1'), ('BPA', '1.01'), ('BPA', '1.01.01'), ('BPA', '1.01.02')]
    rows = (balance_document('2019-12-31', '2020-03-30', 37102, '2018-12-31', 42790, accounts=parents)
            + balance_document('2020-03-31', '2020-06-29', 32852, '2019-12-31', 37102, scale='UNIDADE', accounts=parents))
    assert declared_scale_suspects(rows, {'min_accounts': 2}) == {}


def test_accounts_that_agree_outweigh_a_jump_in_some_lines():
    """Azevedo & Travassos: two DVA lines 1000x apart between documents whose labels the other accounts confirm."""
    agree = (balance_document('2024-03-31', '2024-05-15', 5, '2023-12-31', 1, scale='UNIDADE', accounts=ACCOUNTS[:3])
             + balance_document('2025-03-31', '2025-05-15', 5, '2024-03-31', Decimal('0.005'), accounts=ACCOUNTS[:3]))
    assert declared_scale_suspects(agree) == {}
    jump = [row('2024-03-31', '2024-01-01', v, r, ref=ref, statement_type='DVA', account_code=code, scale=scale, canonical_id=f'{ref}{code}')
            for ref, r, scale, v in (('2024-03-31', '2024-05-15', 'UNIDADE', 5000), ('2025-03-31', '2025-05-15', 'MIL', 5000000)) for code in ('7.03', '7.05')]
    assert set(declared_scale_suspects(jump))  # a tie between labels: both sides
    assert declared_scale_suspects(agree + jump) == {}


def test_normalization_without_the_guard_is_unchanged():
    rows = springer()
    assert normalize_dimension_rows(rows) == normalize_dimension_rows(rows, None) == normalize_dimension_rows(rows, {})
    assert not any(r.get('declared_scale_contradiction') for r in normalize_dimension_rows(rows))


def test_scale_guard_is_validated_and_its_status_has_a_cause():
    for guard_ in (True, {}, {'version': 'v', 'ratio_min': 3000}, {'version': 'v', 'min_accounts': 0}):
        with pytest.raises(ValueError):
            ComparabilityPolicy(dict(DEFAULT, declared_scale_guard=guard_))
    assert gd._reason_cause('declared_scale_contradicted') == 'dimension_or_scale_mismatch'


# Item 7: gap diagnosis names the operand of the accumulated route

ABSENT = {'selected': True, 'reasons': ['account_period_not_available_at_cutoff'], 'origins': [], 'value': None}
PRESENT = {'selected': True, 'reasons': [], 'origins': ['o'], 'value': '1'}


def locamerica(end, periods, status):
    """TTM with no valid route: the quarter route misses the 1T17 accumulated, the accumulated route misses ``status``."""
    quarter = {'method': 'compatible_ytd_difference', 'window_end': end, 'inputs': [{'method': 'reported'}, {}], 'operand_status': [PRESENT, ABSENT]}
    return {'method': 'mapped:cfo', 'inputs': [{
        'selected_route': 'sum_four_consecutive_quarters_at_current_cutoff', 'comparison': 'no_valid_route', 'period_end': end,
        'quarter_sum_route': {'calculation': {'method': 'sum_four_consecutive_quarters_at_current_cutoff', 'window_end': end, 'inputs': [quarter], 'operand_status': [dict(ABSENT, origins=['o'])]}},
        'accumulated_route': {'calculation': {'method': 'prior_annual_plus_current_ytd_minus_prior_ytd', 'component_periods': periods,
                                              'inputs': [{} if s is ABSENT else {'method': 'reported'} for s in status], 'operand_status': status}}}]}


def document_index():
    def doc(key, ref, filed):
        return {'document_key': key, 'company_id': 'L', 'reference_date': ref, 'document_type': 'ITR', 'filing_version': 1, 'filing_date': filed, 'regimes': [False]}
    return {('L', r): [doc(k, r, f)] for k, r, f in [('DFP16', '2016-12-31', '2017-03-30'), ('ITR1T17', '2017-03-31', '2017-05-10')]}


CELL = dict(company_id='L', reference_date='2017-06-30', variable='cfo_ttm', knowledge_date='2017-08-01', consolidated=True,
            reasons=['account_period_not_available_at_cutoff', 'missing_or_restricted_component'])
SECOND = [['2016-01-01', '2016-12-31'], ['2017-01-01', '2017-06-30'], ['2016-01-01', '2016-06-30']]


def test_primary_operand_is_the_one_the_accumulated_route_misses_with_the_key():
    tree = locamerica('2017-06-30', SECOND, [ABSENT, PRESENT, PRESENT])
    causes, operand, operands = gd.classify(CELL, json.dumps(tree), document_index())
    assert operand == 'YTD_prior' and causes[0] == 'scope_transition_blocked'  # the v16.2 label
    causes, operand, operands = gd.classify(CELL, json.dumps(tree), document_index(), named=True)
    assert operand == 'FY_prior_DFP' and causes[0] == 'scope_transition_blocked'
    assert [o['role'] for o in operands] == ['FY_prior_DFP', gd.SAME_YEAR_YTD]


def test_same_year_accumulated_gets_its_own_name_only_with_the_key():
    node = {'method': 'compatible_ytd_difference', 'inputs': [{'method': 'reported'}, {}], 'operand_status': [PRESENT, ABSENT]}
    assert gd.absent_operands(node, '2017-06-30') == [('YTD_prior', ('2017-01-01', '2017-03-31'))]
    assert gd.absent_operands(node, '2017-06-30', True) == [(gd.SAME_YEAR_YTD, ('2017-01-01', '2017-03-31'))]


def test_operand_naming_flows_from_the_configuration_and_is_validated(tmp_path):
    partitions = tmp_path / 'p'
    partitions.mkdir()
    tree = locamerica('2017-06-30', SECOND, [ABSENT, PRESENT, PRESENT])
    common = dict(company_id='L', knowledge_date='2017-08-01', variable='cfo_ttm', reasons=CELL['reasons'], calculation_route='', evidence_class='', hypotheses_json='[]',
                  requested_consolidated=True, consolidated=True)
    pl.DataFrame([dict(common, reference_date='2017-03-31', value=1.0, calculation_json='{}'), dict(common, reference_date='2017-06-30', value=None, calculation_json=json.dumps(tree))]).write_parquet(partitions / 'L.parquet')
    docs_path = tmp_path / 'documents.parquet'
    pl.DataFrame([d for found in document_index().values() for d in found]).write_parquet(docs_path)
    def operand(naming):
        cells, _ = gd.diagnose(partitions, docs_path, ['cfo_ttm'], None, naming)
        return cells.filter(pl.col('reference_date') == '2017-06-30')['primary_operand'].item()
    assert operand(None) == 'YTD_prior' and operand({'version': 'v17'}) == 'FY_prior_DFP'
    with pytest.raises(gd.GapDiagnosticsError):
        operand(True)


# Item 8: dead code

def test_dead_code_is_gone():
    assert not hasattr(accounting_controls, 'source_exponent') and not hasattr(reintegrate_panel, '_write_bounded')
