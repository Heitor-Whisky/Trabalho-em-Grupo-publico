"""EBITDA divulgado como coluna própria e como último recurso dentro do próprio ebitda_ttm (decisão de 28/11/2026; D9 revista em 08/12/2026).

ebitda_disclosed_* recebe o divulgado sem ajuste da janela exata, conhecido no corte. Onde o cálculo deixa o ebitda_* vazio, ele recebe o
divulgado, marcado por célula; a margem e a dívida sobre EBITDA herdam. No estimado, a ordem é calculado, divulgado, estimado."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

from marketdata.analytics.advanced_indicators import unavailable
from marketdata.analytics.comparability_policy import selected_evidence
from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.analytics.knowledge_quarters import Cell
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from tests.test_disclosed_ebitda_judge import calculator, record, values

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
