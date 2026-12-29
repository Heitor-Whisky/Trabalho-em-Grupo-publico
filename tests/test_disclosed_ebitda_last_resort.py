"""EBITDA divulgado como coluna própria e como último recurso dentro do próprio ebitda_ttm (decisão de 28/11/2026; D9 revista em 08/12/2026).

ebitda_disclosed_* recebe o divulgado sem ajuste da janela exata, conhecido no corte. Onde o cálculo deixa o ebitda_* vazio, ele recebe o
divulgado, marcado por célula; a margem e a dívida sobre EBITDA herdam. No estimado, a ordem é calculado, divulgado, estimado."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.analytics.advanced_indicators import unavailable
from marketdata.analytics.comparability_policy import selected_evidence
from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.scope_policy import ScopePolicy
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from tests.test_disclosed_ebitda_judge import calculator, record, values
from tests.test_knowledge_quarters import row
from tests.test_scope_policy import SETTINGS, inventory

POLICY = {'enabled': True, 'version': 'teste', 'accepted_proofs': ['declarado', 'conciliacao', 'rotulo_sem_qualificador']}


def run(tmp_path, out, records=None, policy=POLICY, **kw):
    a = calculator(values(), [record(tmp_path)] if records is None else records, **kw)
    full = {f'{name}_{suffix}': unavailable('absent') for name in ('ebitda', 'ebitda_disclosed', 'dda_income') for suffix in ('quarter', 'ttm')}
    full.update(out)
    a._disclosed_ebitda_last_resort(full, '2023-03-31', policy)
    return full


def test_disclosed_fills_its_own_column_and_the_empty_ebitda(tmp_path):
    out = run(tmp_path, {})
    assert out['ebitda_disclosed_quarter'].value == 105
    cell = out['ebitda_quarter']
    assert cell.value == 105 and cell.calculation['ebitda_last_resort']['source'] == 'divulgado'
    assert cell.calculation['ebitda_last_resort']['calculated_reasons'] == ['absent']
    assert any(n.get('method') == 'externally_disclosed_exact_period' for n in selected_evidence(cell.calculation))
    assert out['dda_income_quarter'].value is None  # a D&A continua vazia
    assert out['ebitda_ttm'].value is None and out['ebitda_ttm'].calculation['ebitda_last_resort']['source'] is None


def test_last_resort_keeps_out_a_disclosed_value_outside_the_band(tmp_path):
    # decisão de 08/12/2026 (cartão, achado 3 da auditoria). EBIT 100, DVA 5, DFC 7: a D&A implícita tem de ficar entre 2,5 e 14
    for value in ('105000', '90', '120'):  # erro de unidade, abaixo do EBIT, acima do dobro da maior fonte
        out = run(tmp_path, {}, records=[record(tmp_path, value)])
        assert out['ebitda_disclosed_quarter'].value == Decimal(value)  # a coluna própria guarda o que foi divulgado
        cell = out['ebitda_quarter']
        assert cell.value is None and 'disclosed_EBITDA_implied_DDA_outside_source_band' in cell.reasons
        assert cell.calculation['ebitda_last_resort']['source'] is None and not cell.calculation['ebitda_last_resort']['implied_dda_band']['inside']
    # sem fonte de D&A, basta não ficar abaixo do EBIT; sem EBIT, não há com o que comparar
    a = calculator(values(dda_dva=None, dda_dfc_candidate=None), [record(tmp_path, '150')])
    full = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
    a._disclosed_ebitda_last_resort(full, '2023-03-31', POLICY)
    assert full['ebitda_quarter'].value == 150 and full['ebitda_quarter'].calculation['ebitda_last_resort']['implied_dda_band']['limits'] == ['0', None]
    a = calculator(values(ebit=None), [record(tmp_path, '150')])
    full = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
    a._disclosed_ebitda_last_resort(full, '2023-03-31', POLICY)
    assert full['ebitda_quarter'].value == 150 and full['ebitda_quarter'].calculation['ebitda_last_resort']['implied_dda_band']['checked'] is False


def test_calculated_comes_first(tmp_path):
    calculated = Cell(Decimal('104'), origins={'a'}, formula='EBIT_plus_validated_result_DDA', calculation={'method': 'm'})
    cell = run(tmp_path, {'ebitda_quarter': calculated})['ebitda_quarter']
    assert cell.value == 104 and cell.origins == {'a'} and cell.calculation['ebitda_last_resort']['source'] == 'calculado'


def test_judge_without_match_is_labelled(tmp_path):
    implied = Cell(Decimal('5'), calculation={'disclosed_ebitda_judge': {'selected': 'disclosed'}})
    cell = run(tmp_path, {'ebitda_quarter': Cell(Decimal('105')), 'dda_income_quarter': implied})['ebitda_quarter']
    assert cell.calculation['ebitda_last_resort']['source'] == 'divulgado_sem_par'


def test_pit_and_proof_guards(tmp_path):
    late = run(tmp_path, {}, records=[record(tmp_path, available='2023-06-01')])
    assert late['ebitda_disclosed_quarter'].value is None and late['ebitda_quarter'].value is None
    unproven = run(tmp_path, {}, policy=POLICY | {'accepted_proofs': ['declarado']})
    assert 'external_disclosure_proof_not_accepted' in unproven['ebitda_disclosed_quarter'].reasons
    assert unproven['ebitda_quarter'].value is None
    broken = run(tmp_path, {}, breaks=['2023-02-15'])
    assert 'external_accounting_break_crossed' in broken['ebitda_disclosed_quarter'].reasons and broken['ebitda_quarter'].value is None


@pytest.mark.parametrize('fault', ['no_catalog', 'proofs', 'overwrite'])
def test_configuration_guards(tmp_path, fault):
    if fault == 'no_catalog':
        a = calculator(values(), [])
        a.engine.disclosed_judge = None
        with pytest.raises(ValueError):
            a._disclosed_ebitda_last_resort({}, '2023-03-31', POLICY)
        return
    with pytest.raises(ValueError):
        if fault == 'proofs':
            run(tmp_path, {}, policy=POLICY | {'accepted_proofs': ['outra']})
        else:
            run(tmp_path, {'ebitda_disclosed_quarter': Cell(Decimal('1'))})


def engine_and_dictionary(tmp_path, value='777'):
    """Sem EBIT: o calculado e o estimado ficam vazios; o catálogo tem o divulgado de doze meses até 2023-09-30."""
    from test_comparability_policy import policy
    from test_knowledge_quarters import docs, row
    d = json.loads(Path('tests/fixtures/indicator_dictionary_round10_current.json').read_text('utf8'))
    rows = []
    for start, end, ref, receipt, dda in [('2022-01-01', '2022-12-31', '2022-12-31', '2023-03-01', 10),
                                          ('2023-01-01', '2023-09-30', '2023-09-30', '2023-11-01', 9),
                                          ('2022-01-01', '2022-09-30', '2023-09-30', '2023-11-01', 6)]:
        for name, v in {'dda_dva': -dda, 'dva_gross': 100, 'dva_net': 100 - dda}.items():
            rule = d['components'][name]
            r = row(end, start, v, receipt, ref=ref, account_code=rule['code'], account_name=rule['names'][0], statement_type=rule['statements'][0])
            r['canonical_id'] += '|' + rule['code']
            rows.append(r)
    dd = docs(rows)
    obs = next(x for x in dd if x['reference_date'] == '2023-09-30')
    engine = SemanticKnowledgeQuarters(rows, dd, obs, comparability_policy=policy())
    pdf = tmp_path / 'r.pdf'
    pdf.write_bytes(b'r')
    rec = record(tmp_path, value, start='2022-10-01', end='2023-09-30', available='2023-10-20', proof='declarado', company_id=obs['company_id'],
                 source={'uri': 'u', 'locator': 'p', 'local_file': str(pdf), 'sha256': hashlib.sha256(b'r').hexdigest(), 'availability_basis': 'b'})
    engine.disclosed_judge = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [rec]})
    return engine, d


def test_calculate_end_to_end_with_the_dictionary_key(tmp_path):
    engine, d = engine_and_dictionary(tmp_path)
    off = ResearchIndicators(engine, d).calculate('2023-09-30')
    assert off['ebitda_ttm'].value is None and off['ebitda_disclosed_ttm'].value is None  # sem a chave, o motor sai igual
    assert 'ebitda_last_resort' not in off['ebitda_ttm'].calculation
    d['disclosed_ebitda_last_resort'] = POLICY
    out = ResearchIndicators(engine, d).calculate('2023-09-30')
    assert out['ebitda_disclosed_ttm'].value == 777
    assert out['ebitda_ttm'].value == 777 and out['ebitda'].value == 777
    assert out['ebitda_ttm'].calculation['ebitda_last_resort']['source'] == 'divulgado'
    assert out['ebitda_estimated_ttm'].value == 777  # calculado, divulgado, estimado
    assert out['ebitda_estimated_ttm'].calculation['ebitda_last_resort']['source'] == 'divulgado'
    assert out['ebitda_quarter'].value is None and out['ebitda_estimated_quarter'].calculation['ebitda_last_resort']['source'] is None
    # a margem e a dívida sobre EBITDA herdam o divulgado (aqui ficam vazias porque não há receita nem dívida)
    assert any(n.get('ebitda_last_resort', {}).get('source') == 'divulgado' for n in selected_evidence(out['ebitda_margin'].calculation))
    assert any(n.get('method') == 'externally_disclosed_exact_period' for n in selected_evidence(out['net_debt_ebitda'].calculation))


def test_panel_gets_the_source_columns(tmp_path):
    import polars as pl

    from marketdata.services.panel_release import delivery_column, last_resort_source
    key = {'company_id': ['C', 'C', 'D', 'D'], 'reference_date': ['2023-12-31'] * 4}
    pl.DataFrame(key | {'variable': ['ebitda_ttm', 'ebitda_estimated_ttm'] * 2, 'value': [105.0, 105.0, 90.0, 80.0],
                        'calculation_json': [json.dumps({'ebitda_last_resort': {'source': s}}) for s in ['divulgado', 'divulgado', 'calculado', 'estimado']]}
                 ).write_parquet(tmp_path / 'analytical_long.parquet')
    panel = pl.DataFrame({'company_id': ['C', 'D'], 'reference_date': ['2023-12-31'] * 2, 'ebitda_ttm': [105.0, 90.0],
                          'ebitda_ttm__dda_scope': ['validado', 'validado']})
    out = last_resort_source(panel, tmp_path)
    assert out['ebitda_ttm__source'].to_list() == ['divulgado', 'calculado']
    assert out['ebitda_estimated_ttm__source'].to_list() == ['divulgado', 'estimado']
    assert out['ebitda_ttm__dda_scope'].to_list() == ['divulgado', 'validado']
    assert delivery_column('ebitda_ttm__source')
    pl.DataFrame(key | {'variable': ['ebitda_ttm'] * 4, 'value': [1.0] * 4, 'calculation_json': ['{}'] * 4}).write_parquet(tmp_path / 'analytical_long.parquet')
    assert last_resort_source(panel, tmp_path).columns == panel.columns  # sem a chave, o painel não muda


def _contract_row(variable, value, calculation=None):
    return {'company_id': 'X', 'reference_date': '2023-12-31', 'variable': variable, 'value': value, 'value_decimal': None if value is None else str(value),
            'reasons': [] if value is not None else ['known_DVA_DFC_scope_divergence'], 'knowledge_date': '2024-03-20', 'observation_document': 'd',
            'consolidated': True, 'comparability_policy_sha256': 's', 'calculation_json': json.dumps(calculation or {}), 'formula': 'f'}


def _integrate(group):
    """As receitas de EBITDA do contrato de integração da v17 sobre uma observação (auditoria de 08/12/2026, achado 1)."""
    from marketdata.services.analytical_contract import _recipes_for_key
    full = json.loads((Path(__file__).parents[1] / 'versionado/audits/v17_20261030/dependency_contract_integracao_v17.json').read_text('utf8'))
    names = ['ebitda_ttm', 'ebitda_estimated_ttm', 'ebitda', 'ebitda_margin']
    contract = {'version': 't', 'recipes': [r for r in full['recipes'] if r['variable'] in names]}
    assert [r['variable'] for r in contract['recipes']] == names
    _recipes_for_key(('X', '2023-12-31'), group, set(), contract, False)
    return {v: (group[v]['value'], json.loads(group[v]['calculation_json']).get('ebitda_last_resort', {}).get('source')) for v in names[:2]}


def _group(ebitda, estimated, dda_income, source, estimated_source):
    return {'ebit_ttm': _contract_row('ebit_ttm', 100.0), 'revenue_ttm': _contract_row('revenue_ttm', 1000.0),
            'dda_income_ttm': _contract_row('dda_income_ttm', dda_income), 'dda_estimated_ttm': _contract_row('dda_estimated_ttm', 30.0),
            'ebitda_ttm': _contract_row('ebitda_ttm', ebitda, {'ebitda_last_resort': {'source': source}}),
            'ebitda_estimated_ttm': _contract_row('ebitda_estimated_ttm', estimated, {'ebitda_last_resort': {'source': estimated_source}}),
            'ebitda': _contract_row('ebitda', ebitda), 'ebitda_margin': _contract_row('ebitda_margin', None)}


def test_a_integracao_nao_apaga_o_divulgado_de_ultimo_recurso():
    # o motor deixou a D&A vazia e pôs o divulgado: a receita ebit + D&A não pode apagar a célula, e o estimado segue a ordem calculado, divulgado, estimado
    group = _group(777.0, 777.0, None, 'divulgado', 'divulgado')
    assert _integrate(group) == {'ebitda_ttm': (777.0, 'divulgado'), 'ebitda_estimated_ttm': (777.0, 'divulgado')}
    assert group['ebitda']['value'] == 777.0 and group['ebitda_margin']['value'] == pytest.approx(0.777)  # a margem herda


def test_a_integracao_que_calcula_o_ebitda_vence_o_divulgado():
    # os trimestres aceitos preencheram a D&A na integração: o calculado vem antes do divulgado, também no estimado
    group = _group(777.0, 777.0, 20.0, 'divulgado', 'divulgado')
    assert _integrate(group) == {'ebitda_ttm': (120.0, 'calculado'), 'ebitda_estimated_ttm': (130.0, 'estimado')}


def test_a_integracao_mantem_a_origem_na_raiz_da_linhagem():
    # a coluna ebitda_ttm__source do painel lê a raiz do calculation_json: a receita não pode tirar o registro de lá
    assert _integrate(_group(120.0, 120.0, 20.0, 'calculado', 'calculado'))['ebitda_ttm'] == (120.0, 'calculado')
    assert _integrate(_group(140.0, 140.0, 40.0, 'divulgado_sem_par', 'divulgado_sem_par'))['ebitda_ttm'] == (140.0, 'divulgado_sem_par')
    vazio = _integrate(_group(None, 130.0, None, None, 'estimado'))
    assert vazio == {'ebitda_ttm': (None, None), 'ebitda_estimated_ttm': (130.0, 'estimado')}


def test_restated_view_last_resort_takes_the_newest_release_unless_older_than_the_statements(tmp_path):
    # researcher, card of 13/12/2026: "O mais recente, se não for anterior"
    from tests.test_disclosed_ebitda_judge import restated
    two = [record(tmp_path, '120', available='2023-04-20', id='velho'), record(tmp_path, '106', available='2023-05-02', id='novo')]
    full = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
    restated(values(), two, '2023-04-15')._disclosed_ebitda_last_resort(full, '2023-03-31', POLICY)
    assert full['ebitda_disclosed_quarter'].value == 106 and full['ebitda_quarter'].value == 106
    full = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
    restated(values(), two, '2023-05-10')._disclosed_ebitda_last_resort(full, '2023-03-31', POLICY)
    reason = 'disclosed_EBITDA_older_than_statements_read_in_restated_view'
    assert full['ebitda_disclosed_quarter'].value is None and reason in full['ebitda_disclosed_quarter'].reasons
    assert full['ebitda_quarter'].value is None and full['ebitda_quarter'].calculation['ebitda_last_resort']['source'] is None


def test_the_old_catalog_only_refuses_a_cell_it_would_write(tmp_path):
    """Rehearsal of 25/12/2026: the last resort fills ebitda_disclosed_ttm and the older catalog (disclosed_values, only Suzano) runs after it on every
    observation. Without a record for the observation it has nothing to say; with one, it still refuses to overwrite."""
    from test_comparability_policy import disclosure
    engine, d = engine_and_dictionary(tmp_path)
    d['disclosed_ebitda_last_resort'] = POLICY
    cells = ResearchIndicators(engine, d).calculate('2023-09-30')
    assert cells['ebitda_disclosed_ttm'].value == 777
    catalog = disclosure(tmp_path)
    old = catalog['records'][0]
    obs = engine.observation
    old.update(company_id='BR_CVM_999999')
    assert DisclosedValues(catalog).for_observation(engine, cells) == {}
    old.update(company_id=obs['company_id'], document_key=obs['document_key'], filing_version=obs['filing_version'], filing_date=obs['filing_date'],
               available_date=obs['filing_date'], consolidated=engine.consolidated)
    with pytest.raises(ValueError, match='must not overwrite'):
        DisclosedValues(catalog).for_observation(engine, cells)


def _contrato_inteiro(tmp_path, group, nome='integracao', sufixo='ttm'):
    """O contrato da v17 pelo caminho da rodada (apply_contract_to_parquet), só com as receitas e as identidades de EBITDA."""
    from marketdata.services.analytical_contract import apply_contract, apply_contract_to_parquet
    full = json.loads((Path(__file__).parents[1] / f'versionado/audits/v17_20261030/dependency_contract_{nome}_v17.json').read_text('utf8'))
    names = [f'ebitda_{sufixo}', f'ebitda_estimated_{sufixo}'] + (['ebitda', 'ebitda_margin'] if sufixo == 'ttm' else [])
    contract = {'schema_version': 1, 'version': 't'} | {k: [r for r in full[k] if r['variable'] in names] for k in ('recipes', 'identities')}
    assert {r['variable'] for r in contract['identities']} == set(names) - {'ebitda_margin'}
    rows = [r | {'variable': r['variable'].replace('_ttm', '_' + sufixo)} for r in group.values()]
    frame = pl.DataFrame(rows, infer_schema_length=None)
    whole, _ = apply_contract(frame, contract)
    apply_contract_to_parquet(frame, contract, tmp_path / 'saida.parquet')
    out = pl.read_parquet(tmp_path / 'saida.parquet')
    assert out.columns == whole.columns and not [c for c in out.columns if c.startswith('__')]
    return dict(out.select('variable', 'value').iter_rows())


@pytest.mark.parametrize('nome', ['integracao', 'reintegracao'])
@pytest.mark.parametrize('sufixo', ['ttm', 'quarter'])
def test_a_identidade_aceita_o_divulgado_com_a_parcela_vazia(tmp_path, nome, sufixo):
    # 025089 em 31/12/2024: a D&A ficou vazia porque o juiz não escolheu; a estimada segue preenchida, e o estimado também leva o divulgado
    out = _contrato_inteiro(tmp_path, _group(777.0, 777.0, None, 'divulgado', 'divulgado'), nome, sufixo)
    assert out[f'ebitda_{sufixo}'] == out[f'ebitda_estimated_{sufixo}'] == 777.0


def _identidades(ebitda, estimated, dda, source, estimated_source):
    from marketdata.services.analytical_contract import validate_contract
    identities = [{'variable': 'ebitda_ttm', 'components': ['ebit_ttm', 'dda_income_ttm']},
                  {'variable': 'ebitda_estimated_ttm', 'components': ['ebit_ttm', 'dda_estimated_ttm']}]
    return validate_contract(pl.DataFrame(list(_group(ebitda, estimated, dda, source, estimated_source).values()), infer_schema_length=None), {'identities': identities})


def test_a_identidade_continua_obrigatoria_fora_do_ultimo_recurso():
    assert _identidades(120.0, 130.0, 20.0, 'calculado', 'estimado')
    assert _identidades(777.0, 777.0, None, 'divulgado', 'divulgado')
    for caso in [(777.0, 777.0, 20.0, 'divulgado', 'divulgado'),    # as duas parcelas preenchidas: a conta vale mesmo com a marca
                 (777.0, 130.0, None, 'calculado', 'estimado'),     # parcela vazia sem a marca
                 (777.0, 130.0, None, None, 'estimado')]:
        with pytest.raises(ValueError, match='identity violated: ebitda_ttm'): _identidades(*caso)
    for caso in [(777.0, 778.0, None, 'divulgado', 'divulgado'),    # o estimado marcado tem de ser o divulgado da coluna calculada
                 (120.0, 777.0, 20.0, 'calculado', 'divulgado'),    # e a calculada tem de ser ela mesma divulgada
                 (777.0, 777.0, None, 'divulgado', 'estimado')]:
        with pytest.raises(ValueError, match='identity violated: ebitda_estimated_ttm'): _identidades(*caso)


def test_a_coluna_ebitda_leva_a_origem_da_celula_que_ela_copia():
    # ebitda é cópia de ebitda_ttm; no piloto do ensaio (025089, 31/12/2024) o valor saía certo e a origem dizia calculado
    for ebitda, dda, source, final in [(777.0, None, 'divulgado', 'divulgado'), (120.0, 20.0, 'calculado', 'calculado'), (777.0, 20.0, 'divulgado', 'calculado')]:
        group = _group(ebitda, ebitda, dda, source, source)
        group['ebitda'] = _contract_row('ebitda', ebitda, {'ebitda_last_resort': {'source': source}})
        for _ in range(2):  # integração e reintegração: a origem que o motor deu não se perde na segunda passada
            _integrate(group)
            record = json.loads(group['ebitda']['calculation_json'])['ebitda_last_resort']
            assert (record['source'], record['engine_source']) == (final, source)


@pytest.mark.parametrize('ebitda,dda,source,esperado', [(777.0, None, 'divulgado', (777.0, 'divulgado')), (120.0, 20.0, 'calculado', (120.0, 'calculado')),
                                                       (None, None, None, (None, None))])
def test_a_reintegracao_com_os_quatro_trimestres_mantem_a_origem_e_o_divulgado(ebitda, dda, source, esperado):
    # a reintegração compara o EBITDA de doze meses com a soma dos quatro trimestres e guarda a rota do motor um nível abaixo; sem a marca na
    # raiz, a receita tomava o divulgado por calculado e o apagava com a D&A vazia
    from marketdata.services.analytical_contract import apply_contract
    full = json.loads((Path(__file__).parents[1] / 'versionado/audits/v17_20261030/dependency_contract_reintegracao_v17.json').read_text('utf8'))
    names = ['ebitda_ttm', 'ebitda_estimated_ttm', 'ebitda', 'ebitda_margin']
    contract = {k: v for k, v in full.items() if k != 'cross_row_ratios'} | {
        'recipes': [r for r in full['recipes'] if r['variable'] in names], 'identities': [r for r in full['identities'] if r['variable'] in names],
        'accepted_quarters': full['accepted_quarters'] | {'flows': [f for f in full['accepted_quarters']['flows'] if f['ttm'] == 'ebitda_ttm']}}
    rows = []
    for end, known in [('2023-03-31', '2023-05-10'), ('2023-06-30', '2023-08-10'), ('2023-09-30', '2023-11-10'), ('2023-12-31', '2024-03-20')]:
        group = _group(ebitda, ebitda, dda, source, source)
        group['ebitda_quarter'] = _contract_row('ebitda_quarter', 194.0, {'ebitda_last_resort': {'source': 'divulgado'}})
        rows += [r | {'reference_date': end, 'knowledge_date': known, 'unit': 'BRL', 'canonical_components': ['c'], 'component_documents': ['d'],
                      'hypotheses_json': '[]', 'pending_checks': [], 'calculation_warnings': [], 'status': 'available', 'evidence_class': 'reported',
                      'hypothesis_dependent': False} for r in group.values()]
    out, _ = apply_contract(pl.DataFrame(rows, infer_schema_length=None), contract)
    cell = out.filter((pl.col('reference_date') == '2023-12-31') & (pl.col('variable') == 'ebitda_ttm')).row(0, named=True)
    lineage = json.loads(cell['calculation_json'])
    assert (cell['value'], lineage['ebitda_last_resort']['source']) == esperado
    if source == 'divulgado':  # a célula passou mesmo pela comparação com os quatro trimestres
        assert lineage['accepted_quarters_candidate']['decision'] == 'existing_valid_route_preserved'


def test_individual_value_enters_only_where_the_company_has_no_consolidated(tmp_path):
    # decisão de 28/12/2026 ("Aceitar só sem controladas"): vale o regime que a política de escopo dá à célula
    alone = row('2023-03-31', '2023-01-01', 10, '2023-05-01', consolidated=False)
    group = row('2023-03-31', '2023-01-01', 10, '2023-05-01')
    individual, consolidated = record(tmp_path, consolidated=False), record(tmp_path)
    for rows, accepted, refused in (([alone], individual, consolidated), ([alone, group], consolidated, individual)):
        documents = inventory(rows)
        regime = KnowledgeQuarters(rows, documents, documents[0], scope_policy=ScopePolicy(SETTINGS)).consolidated
        for entry, value in ((accepted, 105), (refused, None)):
            a = calculator(values(), [entry])
            a.engine.consolidated = regime
            out = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
            a._disclosed_ebitda_last_resort(out, '2023-03-31', POLICY)
            assert out['ebitda_quarter'].value == value


LABEL = {'enabled': True, 'version': 'teste', 'tolerance_relative': '0.01', 'source': 'cartão de 28/12/2026'}
LABEL_REASON = 'disclosed_EBITDA_labelled_consolidated_not_proven_by_individual_DDA'


def individual(vals, records, label=LABEL, reason='no_consolidated_in_known_inventory_individual_inherited', **kw):
    """Uma observação que lê o balanço individual, com as duas chaves do divulgado e a do rótulo."""
    a = calculator(vals, records, **kw)
    a.engine.consolidated, a.engine.scope_resolution = False, {'reason': reason}
    a.dictionary['disclosed_ebitda_individual_label'] = label
    return a


def last_resort(a):
    full = {f'{n}_{s}': unavailable('absent') for n in ('ebitda', 'ebitda_disclosed', 'dda_income') for s in ('quarter', 'ttm')}
    a._disclosed_ebitda_last_resort(full, '2023-03-31', POLICY)
    return full


def test_a_consolidated_label_enters_with_the_proof_of_the_individual_dda(tmp_path):
    # pesquisador, cartão de 28/12/2026, "Aceitar com prova na conta". EBIT 100, DVA 5, DFC 7
    for value, side in (('105', 'DVA'), ('107', 'DFC')):
        out = last_resort(individual(values(), [record(tmp_path, value)]))
        assert out['ebitda_quarter'].value == out['ebitda_disclosed_quarter'].value == Decimal(value)
        proof = out['ebitda_quarter'].calculation['disclosed_ebitda_individual_label']
        assert proof['proven_by'] == [side] and proof['record_consolidated'] and not proof['statements_consolidated']
        judged = individual(values(), [record(tmp_path, value)]).result_dda('2023-03-31', False)
        assert judged.value == Decimal(value) - 100 and judged.calculation['disclosed_ebitda_judge']['selected'] == side


def test_a_consolidated_label_without_proof_stays_out_with_the_cause(tmp_path):
    # 105,06 cabe em 1% do EBITDA e na faixa do último recurso, mas não em 1% da D&A: a prova é sobre a D&A
    for vals, value in ((values(), '105.06'), (values(), '106'), (values(ebit=None), '105'), (values(dda_dva=0, dda_dfc_candidate=None), '100')):
        out = last_resort(individual(vals, [record(tmp_path, value)]))
        assert out['ebitda_quarter'].value is None and out['ebitda_quarter'].calculation['ebitda_last_resort']['source'] is None
        assert out['ebitda_disclosed_quarter'].value is None and LABEL_REASON in out['ebitda_disclosed_quarter'].reasons
    # para o juiz é como se não houvesse registro: a causa antiga fica
    judged = individual(values(), [record(tmp_path, '106')]).result_dda('2023-03-31', False)
    assert judged.value is None and 'disclosed_EBITDA_judge_unusable' not in judged.reasons and LABEL_REASON not in judged.reasons
    from marketdata.services.gap_diagnostics import REASON_CAUSE
    assert REASON_CAUSE[LABEL_REASON] == 'indicator_scope_unresolved'


def test_the_label_rule_is_off_without_the_key_and_only_reads_companies_without_consolidated(tmp_path):
    rec = [record(tmp_path, '105')]
    fora = [individual(values(), rec, label=None), individual(values(), rec, label=LABEL | {'enabled': False}),
            individual(values(), rec, reason='explicit_scope_preserved'),
            individual(values(), rec, reason='individual_for_series_consistency_immaterial_consolidated_difference')]
    for a in fora:
        out = last_resort(a)
        assert out['ebitda_quarter'].value is None and out['ebitda_disclosed_quarter'].reasons == {'absent'}
    # o caminho inverso não existe: a observação consolidada não lê registro individual
    a = calculator(values(), [record(tmp_path, '105', consolidated=False)])
    a.dictionary['disclosed_ebitda_individual_label'] = LABEL
    assert last_resort(a)['ebitda_quarter'].value is None
    # o registro do próprio individual vem antes e não precisa da prova
    out = last_resort(individual(values(), [record(tmp_path, '105'), record(tmp_path, '106', id='ind', consolidated=False)]))
    assert out['ebitda_quarter'].value == 106 and 'disclosed_ebitda_individual_label' not in out['ebitda_quarter'].calculation
    with pytest.raises(ValueError, match='label tolerance'):
        last_resort(individual(values(), rec, label=LABEL | {'tolerance_relative': '0.5'}))


def test_the_label_rule_keeps_the_guards_of_the_disclosed_value(tmp_path):
    late = last_resort(individual(values(), [record(tmp_path, '105', available='2023-06-01')]))
    assert late['ebitda_quarter'].value is None and late['ebitda_disclosed_quarter'].reasons == {'absent'}
    broken = last_resort(individual(values(), [record(tmp_path, '105')], breaks=['2023-02-15']))
    assert 'external_accounting_break_crossed' in broken['ebitda_disclosed_quarter'].reasons
    # na visão reapresentada, o divulgado mais velho que a reapresentação lida continua fora, mesmo com a prova na conta
    from tests.test_disclosed_ebitda_judge import restated
    for filed, value in (('2023-04-15', 105), ('2023-05-10', None)):
        a = restated(values(), [record(tmp_path, '105', available='2023-04-20')], filed)
        a.engine.consolidated, a.engine.scope_resolution = False, {'reason': 'documented_consolidated_absence_individual_inherited'}
        a.dictionary['disclosed_ebitda_individual_label'] = LABEL
        assert last_resort(a)['ebitda_quarter'].value == value
