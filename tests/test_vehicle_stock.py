"""Prior-year stock of a vehicle company in the integration contract (marketdata/services/vehicle_stock.py; decision of 08/12/2026)."""
import copy
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.services import vehicle_stock
from marketdata.services.analytical_contract import apply_contract
from marketdata.services.gap_diagnostics import _reason_cause

ROOT = Path(__file__).resolve().parents[1]
END = '2018-06-30'
PRIOR_END = '2017-06-30'


def rows(company, end, values, knowledge='2018-08-01'):
    return [dict(company_id=company, reference_date=end, knowledge_date=knowledge, observation_document=f'{company}|{end}',
                 consolidated=True, variable=k, value=v, value_decimal=str(v) if v is not None else None, reasons=[], formula='stage',
                 status='available' if v is not None else 'unavailable', canonical_components=[k], component_documents=[f'{company}|{end}'],
                 hypothesis_dependent=False, evidence_class='reported', hypotheses_json='[]', pending_checks=[], calculation_json='{}')
            for k, v in values.items()]


def successor(assets=2000.0, prior=20.0):
    return dict(assets=assets, assets_prior_year_at_current_cutoff=prior, assets_average=(assets + prior) / 2,
                equity_total=1000.0, equity_total_prior_year_at_current_cutoff=10.0, equity_total_average=505.0,
                equity_controlling=1000.0, equity_controlling_average=505.0,
                invested_capital=1500.0, invested_capital_prior_year=15.0, invested_capital_average=757.5,
                net_income_total_ttm=300.0, nopat=200.0, roa_ttm=300.0 / ((assets + prior) / 2), roe_total_ttm=300.0 / 505.0,
                roic=200.0 / 757.5)


def settings(successions=()):
    return {'version': 'teste', 'ratio': 20, 'detector': {'current': 'assets', 'prior': 'assets_prior_year_at_current_cutoff'},
            'stocks': [{'average': 'assets_average', 'current': 'assets', 'prior': 'assets_prior_year_at_current_cutoff'},
                       {'average': 'equity_total_average', 'current': 'equity_total', 'prior': 'equity_total_prior_year_at_current_cutoff'},
                       {'average': 'equity_controlling_average', 'current': 'equity_controlling'},
                       {'average': 'invested_capital_average', 'current': 'invested_capital', 'prior': 'invested_capital_prior_year'}],
            'dependents': ['roa_ttm', 'roe_total_ttm', 'roic'], 'successions': list(successions)}


def contract(vehicle=None):
    recipes = [dict(variable='assets_average', components=['assets', 'assets_prior_year_at_current_cutoff'], operation='mean',
                    formula='mean', positive_components=True),
               dict(variable='equity_total_average', components=['equity_total', 'equity_total_prior_year_at_current_cutoff'],
                    operation='mean', formula='mean', positive_components=True),
               dict(variable='roa_ttm', components=['net_income_total_ttm', 'assets_average'], operation='ratio', formula='roa'),
               dict(variable='roe_total_ttm', components=['net_income_total_ttm', 'equity_total_average'], operation='ratio', formula='roe'),
               # skipped unless a component changed, as in the v17 contract
               dict(variable='equity_controlling_average', components=['equity_controlling', 'equity_total_prior_year_at_current_cutoff'],
                    operation='mean', formula='mean', positive_components=True, only_if_dependency_changed=True)]
    out = dict(schema_version=1, version='c1', lineage_mode='embedded', recipes=recipes)
    if vehicle is not None:
        out[vehicle_stock.KEY] = vehicle
    return out


def cells(frame, company='S'):
    return {r['variable']: r for r in frame.filter(pl.col('company_id') == company).to_dicts()}


SUCCESSION = {'company_id': 'S', 'predecessor_company_id': 'P', 'effective_date': '2017-07-01', 'evidence': 'x.json', 'evidence_sha256': 'x'}


def test_without_the_key_nothing_changes():
    frame = pl.DataFrame(rows('S', END, successor()), infer_schema_length=None)
    out, _ = apply_contract(frame, contract())
    c = cells(out)
    assert c['assets_average']['value'] == 1010.0 and c['roic']['value'] == pytest.approx(200.0 / 757.5)


def test_vehicle_without_succession_every_mean_stock_and_dependent_is_na_with_cause():
    frame = pl.DataFrame(rows('S', END, successor()), infer_schema_length=None)
    out, changes = apply_contract(frame, contract(settings()))
    c = cells(out)
    for name in ['assets_average', 'equity_total_average', 'equity_controlling_average', 'invested_capital_average',
                 'roa_ttm', 'roe_total_ttm', 'roic']:
        assert c[name]['value'] is None, name
        assert vehicle_stock.NA_REASON in c[name]['reasons'], name
    assert c['assets_prior_year_at_current_cutoff']['value'] == 20.0  # the shell's balance stays as reported
    assert c['assets']['value'] == 2000.0 and c['net_income_total_ttm']['value'] == 300.0
    assert json.loads(c['assets_average']['calculation_json'])['method'] == 'vehicle_prior_year_stock_na'
    nulled = changes.filter(pl.col('variable') == 'assets_average')
    assert nulled['value'].to_list()[-1] is None
    assert _reason_cause(vehicle_stock.NA_REASON) == 'vehicle_company_prior_year_stock'


def test_detector_is_strict_one_twentieth_and_needs_positive_stocks():
    for prior, fires in [(100.0, False), (99.0, True), (0.0, False), (None, False)]:
        group = {r['variable']: r for r in rows('S', END, dict(assets=2000.0, assets_prior_year_at_current_cutoff=prior))}
        assert (vehicle_stock.detect(settings(), group) is not None) is fires, prior


def test_documented_predecessor_with_twelve_months_after_effective_date():
    pred = rows('P', PRIOR_END, dict(assets=1800.0, equity_total=900.0, equity_controlling=900.0, invested_capital=1400.0), knowledge='2017-08-01')
    frame = pl.DataFrame(rows('S', END, successor()), infer_schema_length=None)
    out, _ = apply_contract(frame, contract(settings([SUCCESSION])), predecessors=pl.DataFrame(pred, infer_schema_length=None))
    c = cells(out)
    assert c['assets_prior_year_at_current_cutoff']['value'] == 1800.0
    assert c['assets_average']['value'] == 1900.0
    assert c['roa_ttm']['value'] == pytest.approx(300.0 / 1900.0)
    assert c['equity_total_average']['value'] == 950.0 and c['roe_total_ttm']['value'] == pytest.approx(300.0 / 950.0)
    assert c['equity_controlling_average']['value'] == 950.0  # its recipe runs because the prior equity changed
    assert c['invested_capital_average']['value'] == 1450.0  # not a recipe: the mean is taken here
    assert c['roic']['value'] is None and vehicle_stock.NOT_RECOMPUTED in c['roic']['reasons']
    assert any(h.get('hypothesis') == vehicle_stock.HYPOTHESIS for h in json.loads(c['assets_prior_year_at_current_cutoff']['hypotheses_json']))
    assert c['assets_prior_year_at_current_cutoff']['component_documents'] == [f'P|{PRIOR_END}']


def test_predecessor_in_the_same_frame_gives_the_same_result():
    full = dict(successor(1800.0, 1700.0), equity_total=900.0, equity_total_prior_year_at_current_cutoff=800.0, equity_controlling=900.0,
                invested_capital=1400.0)
    pred = rows('P', PRIOR_END, full, knowledge='2017-08-01')
    together = pl.DataFrame(pred + rows('S', END, successor()), infer_schema_length=None)
    out, _ = apply_contract(together, contract(settings([SUCCESSION])))
    assert cells(out)['assets_average']['value'] == 1900.0
    assert cells(out, 'P')['assets']['value'] == 1800.0


def test_window_starting_before_the_effective_date_is_na():
    late = dict(SUCCESSION, effective_date='2017-07-02')
    pred = rows('P', PRIOR_END, dict(assets=1800.0, equity_total=900.0, equity_controlling=900.0, invested_capital=1400.0), knowledge='2017-08-01')
    out, _ = apply_contract(pl.DataFrame(rows('S', END, successor()), infer_schema_length=None), contract(settings([late])),
                            predecessors=pl.DataFrame(pred, infer_schema_length=None))
    c = cells(out)
    assert c['assets_average']['value'] is None and vehicle_stock.NA_REASON in c['assets_average']['reasons']


@pytest.mark.parametrize('knowledge,absent,reason', [('2018-09-01', False, vehicle_stock.NOT_KNOWN), ('2017-08-01', True, vehicle_stock.UNAVAILABLE)])
def test_predecessor_not_known_or_absent_is_na_with_its_cause(knowledge, absent, reason):
    pred = rows('P', PRIOR_END, dict(assets=1800.0, equity_total=900.0, equity_controlling=900.0, invested_capital=1400.0), knowledge=knowledge)
    out, _ = apply_contract(pl.DataFrame(rows('S', END, successor()), infer_schema_length=None), contract(settings([SUCCESSION])),
                            predecessors=None if absent else pl.DataFrame(pred, infer_schema_length=None))
    c = cells(out)
    assert c['assets_average']['value'] is None and reason in c['assets_average']['reasons']
    assert c['roa_ttm']['value'] is None and reason in c['roa_ttm']['reasons']
    assert _reason_cause(reason) == 'vehicle_company_prior_year_stock'


def test_an_unlisted_mean_stock_stops_the_pass():
    frame = pl.DataFrame(rows('S', END, dict(successor(), new_stock_average=1.0)), infer_schema_length=None)
    with pytest.raises(ValueError, match='fora da regra'):
        apply_contract(frame, contract(settings()))


def test_malformed_rule_is_refused():
    bad = copy.deepcopy(settings())
    bad['dependents'].append('assets_average')
    with pytest.raises(ValueError):
        vehicle_stock.validate(bad, check_evidence=False)
    with pytest.raises(ValueError, match='sha256'):
        vehicle_stock.validate(settings([SUCCESSION]))


def test_registry_of_the_repository_is_valid_and_written_into_the_contracts():
    from marketdata.live.update import _vehicle_settings
    loaded = _vehicle_settings(ROOT)
    assert loaded['ratio'] == 20 and len(loaded['successions']) == 6
    smiles = next(e for e in loaded['successions'] if e['company_id'] == 'BR_CVM_024252')
    assert smiles['predecessor_company_id'] == 'BR_CVM_023140' and smiles['effective_date'] == '2017-07-01'
    v17 = json.loads((ROOT / 'versionado/audits/v17_20261030/dependency_contract_integracao_v17.json').read_text('utf8'))
    averages = {r['variable'] for r in v17['recipes'] if r['variable'].endswith('_average')}
    assert averages <= {s['average'] for s in loaded['stocks']}


FLOWS = {'flows': ['*_ttm', '*_ttm_prior_year_at_current_cutoff', '*_ttm_yoy*', 'ebitda'],
         'growth': ['*_ttm_prior_year_at_current_cutoff', '*_ttm_yoy*']}


def flow_frame(next_year=True):
    vehicle = dict(successor(), revenue_quarter=100.0, revenue_ttm=150.0, revenue_ttm_prior_year_at_current_cutoff=0.0, revenue_ttm_yoy=None,
                   ebitda=50.0)
    later = dict(successor(2200.0, 2000.0), revenue_quarter=120.0, revenue_ttm=480.0, revenue_ttm_prior_year_at_current_cutoff=150.0,
                 revenue_ttm_yoy=2.2, ebitda=90.0)
    data = rows('S', END, vehicle)
    if next_year:
        data += rows('S', '2019-06-30', later, knowledge='2019-08-01')
    return pl.DataFrame(data, infer_schema_length=None)


def flow_contract(successions=()):
    c = contract(dict(settings(successions), **FLOWS))
    c['recipes'].append(dict(variable='ebitda', components=['ebitda_ttm'], operation='alias', formula='alias'))
    return c


def test_twelve_month_flows_of_the_vehicle_and_next_year_growth_are_na_with_cause():
    frame = flow_frame().with_columns(pl.col('variable'))
    frame = pl.concat([frame, pl.DataFrame(rows('S', END, dict(ebitda_ttm=50.0)) + rows('S', '2019-06-30', dict(ebitda_ttm=90.0), knowledge='2019-08-01'),
                                           infer_schema_length=None)], how='diagonal_relaxed')
    out, _ = apply_contract(frame, flow_contract())
    now = {r['variable']: r for r in out.filter(pl.col('reference_date') == END).to_dicts()}
    later = {r['variable']: r for r in out.filter(pl.col('reference_date') == '2019-06-30').to_dicts()}
    for name in ['revenue_ttm', 'revenue_ttm_prior_year_at_current_cutoff', 'ebitda_ttm', 'ebitda', 'net_income_total_ttm']:
        assert now[name]['value'] is None and vehicle_stock.FLOW_REASON in now[name]['reasons'], name
    assert now['revenue_quarter']['value'] == 100.0  # the quarter alone is the company's own
    for name in ['revenue_ttm_prior_year_at_current_cutoff', 'revenue_ttm_yoy']:
        assert later[name]['value'] is None and vehicle_stock.GROWTH_REASON in later[name]['reasons'], name
    assert later['revenue_ttm']['value'] == 480.0 and later['assets_average']['value'] == 2100.0
    assert _reason_cause(vehicle_stock.FLOW_REASON) == _reason_cause(vehicle_stock.GROWTH_REASON) == 'vehicle_company_prior_year_stock'


def test_flows_stay_when_the_window_starts_after_the_documented_effective_date():
    frame = pl.concat([flow_frame(False), pl.DataFrame(rows('S', END, dict(ebitda_ttm=50.0)), infer_schema_length=None)], how='diagonal_relaxed')
    keys = vehicle_stock.flow_keys(dict(settings([SUCCESSION]), **FLOWS), frame.to_dicts())
    assert keys == set()
    assert vehicle_stock.flow_keys(dict(settings(), **FLOWS), frame.to_dicts()) == {('S', END)}


def detector(**flags):
    s = dict(settings(), **FLOWS)
    s['detector'] = dict(s['detector'], **flags)
    return s


def test_a_prior_year_balance_of_zero_fires_only_with_prior_zero():
    # decisão do pesquisador de 13/12/2026 (achado 7 da auditoria de 08/12/2026): zero é a casca no extremo
    group = {r['variable']: r for r in rows('S', END, dict(assets=2000.0, assets_prior_year_at_current_cutoff=0.0))}
    assert vehicle_stock.detect(settings(), group) is None
    assert vehicle_stock.detect(detector(prior_zero=True), group)[1:] == (0, 'prior_year_quarter_end')
    negative = {r['variable']: r for r in rows('S', END, dict(assets=2000.0, assets_prior_year_at_current_cutoff=-5.0))}
    assert vehicle_stock.detect(detector(prior_zero=True), negative) is None


def shell_frame(december=50.0, known='2018-03-15'):
    # sem ativo de doze meses antes; o balanço de 31/12/2017 da própria companhia é a casca
    data = rows('S', END, dict(successor(), assets_prior_year_at_current_cutoff=None, assets_average=None, revenue_ttm=150.0, revenue_ttm_prior_year_at_current_cutoff=None))
    data += rows('S', '2017-12-31', dict(successor(assets=december, prior=december), revenue_ttm=1.0,
                                        revenue_ttm_prior_year_at_current_cutoff=1.0), knowledge=known)
    return pl.DataFrame(data, infer_schema_length=None)


def test_without_the_prior_year_balance_the_oldest_balance_of_the_window_decides():
    # decisão do pesquisador de 13/12/2026 (segundo cartão, depois da revisão independente do PR 88)
    on = contract(detector(oldest_in_window=True))
    out, _ = apply_contract(shell_frame(), on)
    c = {r['variable']: r for r in out.filter(pl.col('reference_date') == END).to_dicts()}
    assert c['revenue_ttm']['value'] is None and vehicle_stock.FLOW_REASON in c['revenue_ttm']['reasons']
    assert c['roa_ttm']['value'] is None and vehicle_stock.NA_REASON in c['roa_ttm']['reasons']
    evidence = json.loads(c['invested_capital_average']['calculation_json'])['vehicle']
    assert evidence['basis'] == 'oldest_balance_in_window' and evidence['prior'] == '50.0'
    assert evidence['prior_observation']['reference_date'] == '2017-12-31' and evidence['prior_observation']['consolidated'] is True
    assert evidence['current_consolidated'] is True
    # off, or an oldest balance that is not a shell, or one not known at the cutoff: nothing changes
    for frame, settings_ in [(shell_frame(), detector()), (shell_frame(december=500.0), detector(oldest_in_window=True)),
                             (shell_frame(known='2018-09-01'), detector(oldest_in_window=True))]:
        assert vehicle_stock.flow_keys(settings_, frame.to_dicts()) == set()
    assert vehicle_stock.flow_keys(detector(oldest_in_window=True), shell_frame().to_dicts()) == {('S', END)}
    # known on the cutoff day itself counts, as for the predecessor
    assert vehicle_stock.flow_keys(detector(oldest_in_window=True), shell_frame(known='2018-08-01').to_dicts()) == {('S', END)}


def test_a_shell_that_received_the_business_inside_the_window_is_caught():
    # 026441 2022-03: R$ 10 mil em junho, 100 mil em setembro e 12 bilhões em dezembro, todos conhecidos no corte
    end = '2018-03-31'
    data = rows('S', end, dict(assets=13000.0, assets_prior_year_at_current_cutoff=None), knowledge='2018-05-10')
    for d, v, k in (('2017-03-31', 1.0, '2017-05-10'), ('2017-06-30', 10.0, '2017-08-10'), ('2017-09-30', 100.0, '2017-11-10'),
                    ('2017-12-31', 12000.0, '2018-03-20'), ('2018-06-30', 14000.0, '2018-08-10')):
        data += rows('S', d, dict(assets=v), knowledge=k)
    index = vehicle_stock.oldest_in_window_index(detector(oldest_in_window=True), data)
    group = {r['variable']: r for r in rows('S', end, dict(assets=13000.0, assets_prior_year_at_current_cutoff=None))}
    oldest = index[(vehicle_stock.OLDEST_IN_WINDOW, 'S', end)]
    assert oldest['reference_date'] == '2017-06-30'  # 2017-03-31 is the prior-year quarter end, outside the window; 2018-06 is after
    assert vehicle_stock.detect(detector(oldest_in_window=True), group, oldest)[1:] == (10, 'oldest_balance_in_window')


def test_an_oldest_balance_of_zero_fires_only_with_prior_zero():
    group = {r['variable']: r for r in rows('S', END, dict(assets=2000.0, assets_prior_year_at_current_cutoff=None))}
    zero = rows('S', '2017-09-30', dict(assets=0.0))[0]
    assert vehicle_stock.detect(detector(oldest_in_window=True), group, zero) is None
    assert vehicle_stock.detect(detector(oldest_in_window=True, prior_zero=True), group, zero)[1:] == (0, 'oldest_balance_in_window')


def test_without_the_knowledge_date_the_rule_stops_instead_of_turning_off():
    frame = shell_frame().drop('knowledge_date')
    with pytest.raises(ValueError, match='knowledge_date'):
        apply_contract(frame, contract(detector(oldest_in_window=True)))


def zero_frame(own_prior=1500.0, known='2017-08-01'):
    # 020540 2011-12: zero na coluna comparativa, R$ 1,5 bi no balanço próprio do ano anterior
    data = rows('S', END, dict(successor(assets=6500.0, prior=0.0), revenue_ttm=150.0, revenue_ttm_prior_year_at_current_cutoff=100.0))
    if own_prior is not None:
        data += rows('S', '2017-06-30', dict(successor(assets=own_prior or 1.0, prior=own_prior or 1.0), assets=own_prior, revenue_ttm=1.0,
                                             revenue_ttm_prior_year_at_current_cutoff=1.0), knowledge=known)
    return pl.DataFrame(data, infer_schema_length=None)


def test_a_zero_counts_only_when_the_own_prior_year_balance_confirms_it():
    # decisão do pesquisador de 13/12/2026 (cartão "Só zero confirmado conta", depois da conferência dos zeros no documento)
    on = detector(prior_zero=True, zero_confirmed=True, oldest_in_window=True)
    assert vehicle_stock.flow_keys(detector(prior_zero=True), zero_frame().to_dicts()) == {('S', END)}  # sem a chave, o zero dispara
    assert vehicle_stock.flow_keys(on, zero_frame().to_dicts()) == set()  # o próprio balanço desmente o zero: 6.500 contra 1.500
    assert vehicle_stock.flow_keys(on, zero_frame(own_prior=0.0).to_dicts()) == {('S', END)}  # zero confirmado
    assert vehicle_stock.flow_keys(on, zero_frame(own_prior=None).to_dicts()) == {('S', END)}  # sem balanço próprio nem da janela: empresa nova
    # sem o balanço do ano anterior, o mais antigo da janela decide (020540 2011-12: R$ 1,5 bi em 31/03/2011, antes do início do painel)
    janela = pl.concat([zero_frame(own_prior=None), pl.DataFrame(rows('S', '2017-09-30', dict(successor(assets=1500.0, prior=1500.0), revenue_ttm=1.0,
                        revenue_ttm_prior_year_at_current_cutoff=1.0), knowledge='2017-11-01'), infer_schema_length=None)], how='diagonal_relaxed')
    assert vehicle_stock.flow_keys(on, janela.to_dicts()) == set()
    assert vehicle_stock.flow_keys(detector(prior_zero=True, zero_confirmed=True, oldest_in_window=True), janela.to_dicts()) == set()
    assert vehicle_stock.flow_keys(on, zero_frame(known='2018-09-01').to_dicts()) == {('S', END)}  # conhecido depois do corte não conta
    assert vehicle_stock.flow_keys(on, zero_frame(own_prior=100.0).to_dicts()) == {('S', END)}  # o próprio balanço é casca: a razão decide
    out, _ = apply_contract(zero_frame(own_prior=100.0), contract(on))
    c = {r['variable']: r for r in out.filter(pl.col('reference_date') == END).to_dicts()}
    evidence = json.loads(c['invested_capital_average']['calculation_json'])['vehicle']
    assert evidence['basis'] == 'own_prior_year_balance_over_zero' and evidence['prior'] == '100.0'
    assert evidence['prior_observation']['reference_date'] == '2017-06-30'
    out, _ = apply_contract(zero_frame(own_prior=None), contract(on))
    c = {r['variable']: r for r in out.filter(pl.col('reference_date') == END).to_dicts()}
    evidence = json.loads(c['invested_capital_average']['calculation_json'])['vehicle']
    assert evidence['zero_confirmed_by'] == 'no_own_prior_year_balance_known_at_cutoff' and evidence['prior'] == '0.0'


def test_the_repository_rule_turns_on_the_detector_flags():
    loaded = vehicle_stock.validate(json.loads((ROOT / 'versionado/live/veiculo.json').read_text('utf8')), check_evidence=False)
    assert loaded['detector']['prior_zero'] is True and loaded['detector']['oldest_in_window'] is True
    assert loaded['detector']['zero_confirmed'] is True
    assert 'fiscal_year_end' not in loaded['detector']
    with pytest.raises(ValueError, match='prior_zero'):
        vehicle_stock.validate(detector(prior_zero='sim'), check_evidence=False)
