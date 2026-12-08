"""EBITDA divulgado como coluna própria e como valor de último recurso (decisão de 28/11/2026; D9 revista em 08/12/2026).

ebitda_disclosed_* recebe o divulgado sem ajuste da janela exata, conhecido no corte. ebitda_with_disclosed_* é a primeira coluna da
ordem com valor, com a origem marcada. O ebitda_ttm continua só cálculo."""
import json
from decimal import Decimal

import pytest

from marketdata.analytics.advanced_indicators import unavailable
from marketdata.analytics.comparability_policy import selected_evidence
from marketdata.analytics.knowledge_quarters import Cell
from tests.test_disclosed_ebitda_judge import JUDGE, calculator, record, values

POLICY = {'enabled': True, 'version': 'teste', 'order': ['ebitda', 'ebitda_disclosed', 'ebitda_estimated'],
          'accepted_proofs': ['declarado', 'conciliacao', 'rotulo_sem_qualificador']}
ESTIMATED = {'enabled': True}


def run(tmp_path, out, records=None, policy=POLICY, judge=JUDGE, estimated=ESTIMATED, **kw):
    a = calculator(values(), [record(tmp_path)] if records is None else records, judge=judge, **kw)
    if estimated:
        a.dictionary['estimated_ebitda'] = estimated
    full = {f'{name}_{suffix}': unavailable('absent') for name in ('ebitda', 'ebitda_disclosed', 'ebitda_estimated') for suffix in ('quarter', 'ttm')}
    full.update(out)
    a._disclosed_ebitda_last_resort(full, '2023-03-31', policy)
    return full


def estimated_cell(value):
    return Cell(Decimal(value), formula='EBIT_plus_estimated_DDA', calculation={'method': 'x', 'estimation_assumption': {'hypothesis': 'h'}})


def test_disclosed_fills_its_own_column_and_the_last_resort(tmp_path):
    out = run(tmp_path, {'ebitda_estimated_quarter': estimated_cell('99')})
    assert out['ebitda_disclosed_quarter'].value == 105
    cell = out['ebitda_with_disclosed_quarter']
    assert cell.value == 105 and cell.calculation['ebitda_last_resort']['source'] == 'divulgado'
    assert [p['column'] for p in cell.calculation['ebitda_last_resort']['passed_over']] == ['ebitda_quarter']
    assert out['ebitda_quarter'].value is None  # o calculado não recebe o divulgado
    assert out['ebitda_disclosed_ttm'].value is None and out['ebitda_with_disclosed_ttm'].value is None  # janela de doze meses sem registro


def test_calculated_comes_first_and_keeps_its_lineage(tmp_path):
    calculated = Cell(Decimal('104'), origins={'a'}, formula='EBIT_plus_validated_result_DDA', calculation={'method': 'm'})
    out = run(tmp_path, {'ebitda_quarter': calculated})
    cell = out['ebitda_with_disclosed_quarter']
    assert cell.value == 104 and cell.origins == {'a'} and cell.calculation['ebitda_last_resort']['source'] == 'calculado'
    assert cell.calculation['ebitda_last_resort']['passed_over'] == []
    assert 'ebitda_last_resort' not in calculated.calculation  # a célula do calculado não é alterada


def test_order_decides_between_disclosed_and_estimated(tmp_path):
    first = run(tmp_path, {'ebitda_estimated_quarter': estimated_cell('99')})
    later = run(tmp_path, {'ebitda_estimated_quarter': estimated_cell('99')},
                policy=POLICY | {'order': ['ebitda', 'ebitda_estimated', 'ebitda_disclosed']})
    assert first['ebitda_with_disclosed_quarter'].value == 105 and later['ebitda_with_disclosed_quarter'].value == 99
    assert later['ebitda_with_disclosed_quarter'].calculation['ebitda_last_resort']['source'] == 'estimado'
    nothing = run(tmp_path, {'ebitda_estimated_quarter': estimated_cell('99')}, records=[],
                  policy=POLICY | {'order': ['ebitda', 'ebitda_disclosed']}, estimated=None)
    assert nothing['ebitda_with_disclosed_quarter'].value is None
    assert 'no_calculated_or_disclosed_EBITDA' in nothing['ebitda_with_disclosed_quarter'].reasons


def test_evidence_class_follows_the_source(tmp_path):
    disclosed = run(tmp_path, {})['ebitda_with_disclosed_quarter']
    assert any(n.get('method') == 'externally_disclosed_exact_period' for n in selected_evidence(disclosed.calculation))
    estimated = run(tmp_path, {'ebitda_estimated_quarter': estimated_cell('99')}, records=[])['ebitda_with_disclosed_quarter']
    assert any('estimation_assumption' in n for n in selected_evidence(estimated.calculation))
    json.dumps(disclosed.calculation, default=str)


def test_pit_and_proof_guards(tmp_path):
    late = run(tmp_path, {}, records=[record(tmp_path, available='2023-06-01')])
    assert late['ebitda_disclosed_quarter'].value is None and late['ebitda_with_disclosed_quarter'].value is None
    unproven = run(tmp_path, {}, policy=POLICY | {'accepted_proofs': ['declarado']})
    assert unproven['ebitda_disclosed_quarter'].value is None
    assert 'external_disclosure_proof_not_accepted' in unproven['ebitda_disclosed_quarter'].reasons
    assert unproven['ebitda_with_disclosed_quarter'].value is None
    broken = run(tmp_path, {}, breaks=['2023-02-15'])
    assert 'external_accounting_break_crossed' in broken['ebitda_disclosed_quarter'].reasons


@pytest.mark.parametrize('fault', ['no_catalog', 'order', 'estimated_off', 'judge_use_disclosed', 'proofs', 'overwrite'])
def test_configuration_guards(tmp_path, fault):
    kw = {}
    out = {}
    policy = POLICY
    if fault == 'order':
        policy = POLICY | {'order': ['ebitda_disclosed', 'ebitda']}
    elif fault == 'estimated_off':
        kw['estimated'] = None
    elif fault == 'judge_use_disclosed':
        kw['judge'] = JUDGE | {'no_match': 'use_disclosed'}
    elif fault == 'proofs':
        policy = POLICY | {'accepted_proofs': ['outra']}
    elif fault == 'overwrite':
        out = {'ebitda_disclosed_quarter': Cell(Decimal('1'))}
    if fault == 'no_catalog':
        a = calculator(values(), [])
        a.engine.disclosed_judge = None
        with pytest.raises(ValueError):
            a._disclosed_ebitda_last_resort({}, '2023-03-31', POLICY)
        return
    with pytest.raises(ValueError):
        run(tmp_path, out, policy=policy, **kw)


def test_judge_use_disclosed_allowed_only_by_explicit_key(tmp_path):
    out = run(tmp_path, {}, judge=JUDGE | {'no_match': 'use_disclosed'}, policy=POLICY | {'judge_no_match_in_ebitda': True})
    assert out['ebitda_with_disclosed_quarter'].value == 105


def test_panel_gets_the_source_column(tmp_path):
    import polars as pl

    from marketdata.services.panel_release import delivery_column, last_resort_source
    pl.DataFrame({'company_id': ['C', 'C', 'D'], 'reference_date': ['2023-12-31'] * 3,
                  'variable': ['ebitda_with_disclosed_ttm', 'ebitda_ttm', 'ebitda_with_disclosed_ttm'], 'value': [105.0, None, None],
                  'calculation_json': [json.dumps({'ebitda_last_resort': {'source': 'divulgado'}}), '{}', '{}']}).write_parquet(tmp_path / 'analytical_long.parquet')
    panel = pl.DataFrame({'company_id': ['C', 'D'], 'reference_date': ['2023-12-31'] * 2, 'ebitda_with_disclosed_ttm': [105.0, None]})
    out = last_resort_source(panel, tmp_path)
    assert out['ebitda_with_disclosed_ttm__source'].to_list() == ['divulgado', None]
    assert delivery_column('ebitda_with_disclosed_ttm__source')
    assert last_resort_source(panel.drop('ebitda_with_disclosed_ttm'), tmp_path).columns == ['company_id', 'reference_date']


def test_calculate_end_to_end_with_the_dictionary_key(tmp_path):
    """Pelo calculate do motor: sem EBIT, o calculado e o estimado ficam vazios e a coluna com recurso leva o divulgado de doze meses."""
    import hashlib
    from pathlib import Path

    from marketdata.analytics.disclosed_values import DisclosedValues
    from marketdata.analytics.research_indicators import ResearchIndicators
    from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
    from test_comparability_policy import policy
    from test_knowledge_quarters import docs, row
    d = json.loads(Path('tests/fixtures/indicator_dictionary_round10_current.json').read_text('utf8'))
    rows = []
    for start, end, ref, receipt, dda in [('2022-01-01', '2022-12-31', '2022-12-31', '2023-03-01', 10),
                                          ('2023-01-01', '2023-09-30', '2023-09-30', '2023-11-01', 9),
                                          ('2022-01-01', '2022-09-30', '2023-09-30', '2023-11-01', 6)]:
        for name, value in {'dda_dva': -dda, 'dva_gross': 100, 'dva_net': 100 - dda}.items():
            rule = d['components'][name]
            r = row(end, start, value, receipt, ref=ref, account_code=rule['code'], account_name=rule['names'][0], statement_type=rule['statements'][0])
            r['canonical_id'] += '|' + rule['code']
            rows.append(r)
    dd = docs(rows)
    obs = next(x for x in dd if x['reference_date'] == '2023-09-30')
    engine = SemanticKnowledgeQuarters(rows, dd, obs, comparability_policy=policy())
    pdf = tmp_path / 'r.pdf'
    pdf.write_bytes(b'r')
    rec = record(tmp_path, '777', start='2022-10-01', end='2023-09-30', available='2023-10-20', proof='declarado', company_id=obs['company_id'],
                 source={'uri': 'u', 'locator': 'p', 'local_file': str(pdf), 'sha256': hashlib.sha256(b'r').hexdigest(), 'availability_basis': 'b'})
    engine.disclosed_judge = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [rec]})
    d['disclosed_ebitda_last_resort'] = POLICY
    out = ResearchIndicators(engine, d).calculate('2023-09-30')
    assert out['ebitda_ttm'].value is None and out['ebitda_estimated_ttm'].value is None
    assert out['ebitda_disclosed_ttm'].value == 777
    assert out['ebitda_with_disclosed_ttm'].value == 777
    assert out['ebitda_with_disclosed_ttm'].calculation['ebitda_last_resort']['source'] == 'divulgado'
    assert out['ebitda_margin'].value is None  # a margem continua só com o calculado
    assert out['ebitda_with_disclosed_quarter'].value is None
    assert 'no_calculated_or_disclosed_EBITDA' in out['ebitda_with_disclosed_quarter'].reasons
    del d['disclosed_ebitda_last_resort']
    off = ResearchIndicators(engine, d).calculate('2023-09-30')
    assert 'ebitda_with_disclosed_ttm' not in off and off['ebitda_disclosed_ttm'].value is None  # sem a chave, o motor sai igual
