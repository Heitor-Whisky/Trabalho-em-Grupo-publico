"""EBITDA divulgado como juiz entre a D&A da DVA e a da DFC (decisão de 28/11/2026; pendência 0o).

O juiz só age onde as duas fontes existem e divergem e há um EBITDA divulgado sem ajuste da mesma janela, conhecido no corte.
Ele nunca vira o EBITDA: só escolhe a fonte documentada cujo EBIT + D&A cabe na tolerância relativa."""
import hashlib
from decimal import Decimal
from types import SimpleNamespace

import pytest

from marketdata.analytics.advanced_indicators import unavailable
from marketdata.analytics.comparability_policy import ComparabilityPolicy, result_metadata
from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.analytics.knowledge_quarters import Cell
from marketdata.analytics.research_indicators import ResearchIndicators

JUDGE = {'enabled': True, 'version': 'teste', 'tolerance_relative': '0.01', 'no_match': 'unavailable',
         'accepted_proofs': ['declarado', 'conciliacao', 'rotulo_sem_qualificador']}


def values(**kw):
    # EBIT 100; DVA 5 e DFC 7 divergem; nada mais bloqueia a DVA
    return dict(ebit=100, dda_dva=5, dva_own_construction=0, dva_gross=100, dva_retained=-5, dva_net=95, discontinued_profit=0,
                continuing_profit=10, net_profit=10, dda_dfc_candidate=7) | kw


def record(tmp_path, value='105', start='2023-01-01', end='2023-03-31', available='2023-04-20', proof='rotulo_sem_qualificador', **kw):
    pdf = tmp_path / 'release.pdf'
    pdf.write_bytes(b'release')
    return {'id': f'r-{start}-{end}-{value}', 'company_id': 'C', 'document_key': 'C|IPE|1', 'filing_version': 1,
            'filing_date': available, 'period_start': start, 'period_end': end, 'measure': 'ebitda_disclosed',
            'definition': 'EBITDA sem ajuste', 'consolidated': True, 'currency': 'BRL', 'scale': 'UNIDADE', 'factor_to_brl': 1,
            'value_original': value, 'available_date': available, 'reviewed_at': '2026-12-06', 'status': 'validated', 'proof': proof,
            'source': {'uri': 'rad', 'locator': 'p. 3', 'local_file': str(pdf), 'sha256': hashlib.sha256(b'release').hexdigest(),
                       'availability_basis': 'entrega no RAD'},
            'limitations': []} | kw


def calculator(vals, records=(), judge=JUDGE, cutoff='2023-05-15', breaks=()):
    catalog = DisclosedValues({'schema_version': 1, 'version': 't', 'records': list(records)})
    engine = SimpleNamespace(rows=[], tolerance=Decimal('.01'), observation={'company_id': 'C'}, consolidated=True,
                             cutoff=cutoff, breaks=list(breaks), disclosed_judge=catalog)
    dictionary = dict(components={}, dda_policy_source='CPC', **({'disclosed_ebitda_judge': judge} if judge else {}))
    a = ResearchIndicators(engine, dictionary)
    a.component = lambda name, end, ttm=False: Cell(Decimal(str(vals[name])), formula=name) if vals.get(name) is not None else unavailable('absent')
    return a


def test_without_the_judge_the_divergence_still_blocks(tmp_path):
    assert calculator(values(), [record(tmp_path)], judge=None).result_dda('2023-03-31', False).reasons >= {'known_DVA_DFC_scope_divergence'}
    off = JUDGE | {'enabled': False}
    assert calculator(values(), [record(tmp_path)], judge=off).result_dda('2023-03-31', False).value is None


def test_disclosed_selects_the_dva(tmp_path):
    cell = calculator(values(), [record(tmp_path, '105')]).result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['primary_source'] == 'DVA'
    assert cell.calculation['comparability'] == 'disclosed_EBITDA_judge_selected_DVA'
    judge = cell.calculation['disclosed_ebitda_judge']
    assert judge['selected'] == 'DVA' and judge['disclosed'] == '105' and judge['dda_dfc'] == '7'
    assert any(o.startswith('disclosed:') for o in cell.origins)


def test_disclosed_selects_the_dfc(tmp_path):
    cell = calculator(values(), [record(tmp_path, '107.5')]).result_dda('2023-03-31', False)
    assert cell.value == 7 and cell.calculation['primary_source'] == 'DFC'
    assert cell.calculation['comparability'] == 'disclosed_EBITDA_judge_selected_DFC'
    assert cell.calculation['disclosed_ebitda_judge']['selected'] == 'DFC'


def test_disclosed_matching_neither_leaves_na_with_cause(tmp_path):
    cell = calculator(values(), [record(tmp_path, '120')]).result_dda('2023-03-31', False)
    assert cell.value is None
    assert cell.reasons >= {'known_DVA_DFC_scope_divergence', 'disclosed_EBITDA_matches_neither_DVA_nor_DFC'}
    assert cell.calculation['disclosed_ebitda_judge']['selected'] is None


def metadata(cell):
    return result_metadata(cell, SimpleNamespace(history=[], comparability_policy=ComparabilityPolicy(), scope_resolution=None))


def test_disclosed_matching_neither_becomes_the_ebitda_when_the_policy_says_so(tmp_path):
    # decisão do pesquisador de 07/12/2026: sem par, vale o divulgado, marcado; a D&A é o divulgado menos o EBIT
    cell = calculator(values(), [record(tmp_path, '112')], judge=JUDGE | {'no_match': 'use_disclosed'}).result_dda('2023-03-31', False)
    assert cell.value == 12 and cell.calculation['primary_source'] == 'disclosed_EBITDA'
    assert cell.calculation['scope_assumption']['hypothesis'] == 'ebitda_taken_from_disclosed_without_DVA_DFC_match'
    assert cell.calculation['disclosed_ebitda_judge']['selected'] == 'disclosed' and not cell.calculation['implied_dda_negative']
    assert cell.calculation['disclosed_ebitda_judge']['implied_dda_band']['limits'] == ['2.5', '14']
    meta = metadata(cell)
    assert meta['evidence_class'] == 'scope_hypothesis' and 'C|IPE|1' in meta['component_documents']
    # decisão de 08/12/2026 (cartão, achado 3 da auditoria): fora da faixa das fontes (metade da menor, dobro da maior), NA com causa
    for value in ('120', '90', '105000'):  # D&A implícita de 20 (acima de 14), negativa, e o erro de unidade
        out = calculator(values(), [record(tmp_path, value)], judge=JUDGE | {'no_match': 'use_disclosed'}).result_dda('2023-03-31', False)
        assert out.value is None and 'disclosed_EBITDA_implied_DDA_outside_source_band' in out.reasons
        assert out.calculation['disclosed_ebitda_judge']['selected'] is None
    # o empate continua vazio
    tie = calculator(values(), [record(tmp_path, '106')], judge=JUDGE | {'no_match': 'use_disclosed', 'tolerance_relative': '0.1'})
    assert 'disclosed_EBITDA_judge_ambiguous' in tie.result_dda('2023-03-31', False).reasons


def test_selection_is_labelled_as_a_scope_hypothesis(tmp_path):
    for value, hypothesis in [('105', 'dda_source_DVA_selected_by_disclosed_EBITDA'), ('107', 'dda_source_DFC_selected_by_disclosed_EBITDA')]:
        cell = calculator(values(), [record(tmp_path, value)]).result_dda('2023-03-31', False)
        assert cell.calculation['scope_assumption']['hypothesis'] == hypothesis
        assert cell.calculation['scope_assumption']['proof'] == ['rotulo_sem_qualificador']
        assert metadata(cell)['evidence_class'] == 'scope_hypothesis'


def test_policy_must_say_what_happens_without_a_match(tmp_path):
    with pytest.raises(ValueError, match='no_match'):
        calculator(values(), [record(tmp_path)], judge={k: v for k, v in JUDGE.items() if k != 'no_match'}).result_dda('2023-03-31', False)


def test_both_within_tolerance_is_ambiguous(tmp_path):
    cell = calculator(values(), [record(tmp_path, '106')], judge=JUDGE | {'tolerance_relative': '0.1'}).result_dda('2023-03-31', False)
    assert cell.value is None and 'disclosed_EBITDA_judge_ambiguous' in cell.reasons


def test_disclosed_known_after_the_cutoff_is_not_used(tmp_path):
    cell = calculator(values(), [record(tmp_path, '105', available='2023-06-01')]).result_dda('2023-03-31', False)
    assert cell.value is None and cell.reasons >= {'known_DVA_DFC_scope_divergence'}
    assert 'disclosed_ebitda_judge' not in cell.calculation


def test_only_the_exact_window_counts(tmp_path):
    cell = calculator(values(), [record(tmp_path, '105', start='2022-04-01')]).result_dda('2023-03-31', False)
    assert cell.value is None and 'disclosed_EBITDA_judge_unusable' not in cell.reasons
    ttm = calculator(values(), [record(tmp_path, '105', start='2023-01-01', end='2023-12-31', available='2024-02-20')],
                     cutoff='2024-03-01').result_dda('2023-12-31', True)
    assert ttm.value == 5 and ttm.calculation['disclosed_ebitda_judge']['window'] == ['2023-01-01', '2023-12-31']


def test_proof_outside_the_accepted_list_makes_the_judge_unusable(tmp_path):
    strict = JUDGE | {'accepted_proofs': ['declarado', 'conciliacao']}
    cell = calculator(values(), [record(tmp_path, '105')], judge=strict).result_dda('2023-03-31', False)
    assert cell.value is None and cell.reasons >= {'disclosed_EBITDA_judge_unusable', 'external_disclosure_proof_not_accepted'}
    assert calculator(values(), [record(tmp_path, '105', proof='declarado')], judge=strict).result_dda('2023-03-31', False).value == 5


def test_break_in_the_window_and_conflicting_records_make_it_unusable(tmp_path):
    cell = calculator(values(), [record(tmp_path, '105')], breaks=['2023-02-01']).result_dda('2023-03-31', False)
    assert cell.value is None and 'external_accounting_break_crossed' in cell.reasons
    two = [record(tmp_path, '105'), record(tmp_path, '107', id='outro')]
    assert 'conflicting_external_disclosures' in calculator(values(), two).result_dda('2023-03-31', False).reasons


def test_not_validated_record_is_unusable(tmp_path):
    cell = calculator(values(), [record(tmp_path, '105', status='pending')]).result_dda('2023-03-31', False)
    assert cell.value is None and 'external_disclosure_not_validated' in cell.reasons


def test_agreeing_sources_never_reach_the_judge(tmp_path):
    cell = calculator(values(dda_dfc_candidate=5), [record(tmp_path, '120')]).result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['comparability'] == 'DFC_within_comparison_limit'
    assert 'disclosed_ebitda_judge' not in cell.calculation


def test_dva_still_passes_its_own_scope_checks(tmp_path):
    cell = calculator(values(dva_own_construction=2), [record(tmp_path, '105')]).result_dda('2023-03-31', False)
    assert cell.value is None and 'own_construction_capitalized_DDA_scope_unresolved' in cell.reasons


def test_catalog_rejects_unknown_proof_and_bad_tolerance(tmp_path):
    with pytest.raises(ValueError, match='proof'):
        DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path, proof='ajustado')]})
    with pytest.raises(ValueError, match='tolerance'):
        calculator(values(), [record(tmp_path)], judge=JUDGE | {'tolerance_relative': '0.7'}).result_dda('2023-03-31', False)


def test_two_documents_that_differ_by_rounding_agree(tmp_path):
    # decisão do pesquisador de 08/12/2026 (cartão): até 0,5% é arredondamento, e vale o documento com mais casas; acima disso, conflito
    catalog = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [
        record(tmp_path, '1234.5', scale='MIL', factor_to_brl=1000, id='milhoes'), record(tmp_path, '1234512', id='milhares')]})
    cell = catalog.for_period('C', True, '2023-01-01', '2023-03-31', '2023-05-15')
    assert cell.value == 1234512 and cell.calculation['rounding_agreement']['selected_record'] == 'milhares'
    far = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path, '100', id='a'), record(tmp_path, '101', id='b')]})
    assert 'conflicting_external_disclosures' in far.for_period('C', True, '2023-01-01', '2023-03-31', '2023-05-15').reasons


def test_the_catalog_identity_does_not_depend_on_where_the_pdf_sits(tmp_path):
    # auditoria de 08/12/2026, achado 8: o mesmo catálogo em outra pasta dá o mesmo digest, e a linhagem não guarda o caminho local
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    one, other = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path / 'a')]}), \
        DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path / 'b')]})
    assert one.digest == other.digest
    cell = one.for_period('C', True, '2023-01-01', '2023-03-31', '2023-05-15')
    assert 'local_file' not in cell.calculation['sources'][0]['source'] and cell.calculation['sources'][0]['source']['sha256']
    assert DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path / 'a', value='106')]}).digest != one.digest


def test_the_observation_document_tolerates_rounding_like_the_period(tmp_path):
    catalog = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [
        record(tmp_path, '1234.5', scale='MIL', factor_to_brl=1000, id='milhoes'), record(tmp_path, '1234512', id='milhares')]})
    engine = SimpleNamespace(observation={'company_id': 'C', 'reference_date': '2023-03-31', 'document_key': 'C|IPE|1', 'filing_version': 1,
                                          'filing_date': '2023-04-20'}, consolidated=True, cutoff='2023-05-15', breaks=[])
    cell = catalog.for_observation(engine, {})['ebitda_disclosed_quarter']
    assert cell.value == 1234512 and cell.calculation['rounding_agreement']['selected_record'] == 'milhares'
    assert 'local_file' not in cell.calculation['sources'][0]['source']


def restated(vals, records, filed, version=2):
    """The as-restated view: every component cell reads one row filed on ``filed``, of a document of version ``version``."""
    a = calculator(vals, records)
    a.engine.latest_known = True
    a.engine.history_by_origin = {'linha': {'canonical_id': 'linha', 'filing_date': filed, 'filing_version': version}}
    a.component = lambda name, end, ttm=False: (Cell(Decimal(str(vals[name])), origins={'linha'}, formula=name)
                                                 if vals.get(name) is not None else unavailable('absent'))
    return a


def test_restated_view_takes_the_most_recent_release(tmp_path):
    # researcher, card of 13/12/2026: in the restated view the newest record known at the cutoff replaces the older one
    two = [record(tmp_path, '120', available='2023-04-20', id='velho'), record(tmp_path, '107.5', available='2023-05-02', id='novo')]
    assert 'conflicting_external_disclosures' in calculator(values(), two).result_dda('2023-03-31', False).reasons
    cell = restated(values(), two, '2023-04-15').result_dda('2023-03-31', False)
    assert cell.value == 7 and cell.calculation['disclosed_ebitda_judge']['disclosed'] == '107.5'


def test_restated_view_refuses_a_release_older_than_the_statements_read(tmp_path):
    cell = restated(values(), [record(tmp_path, '105', available='2023-04-20')], '2023-05-10').result_dda('2023-03-31', False)
    assert cell.value is None and 'disclosed_EBITDA_judge_unusable' in cell.reasons
    assert 'disclosed_EBITDA_older_than_statements_read_in_restated_view' in cell.reasons
    same_day = restated(values(), [record(tmp_path, '105', available='2023-04-20')], '2023-04-20').result_dda('2023-03-31', False)
    assert same_day.value == 5


def test_records_that_agree_in_value_but_not_in_definition_conflict(tmp_path):
    two = [record(tmp_path, '105'), record(tmp_path, '105', id='ajustado', definition='EBITDA ajustado')]
    assert 'conflicting_external_disclosures' in calculator(values(), two).result_dda('2023-03-31', False).reasons


def test_restated_view_ignores_a_first_version_filed_after_the_release(tmp_path):
    # independent review of PR 88 (N1): a release often precedes the DFP itself by days; only a restatement after it counts
    cell = restated(values(), [record(tmp_path, '105', available='2023-04-20')], '2023-05-10', version=1).result_dda('2023-03-31', False)
    assert cell.value == 5


def test_restated_view_without_dated_rows_leaves_the_disclosed_unchecked(tmp_path):
    a = restated(values(), [record(tmp_path, '105', available='2023-04-20')], '2023-04-15')
    a.engine.history_by_origin = {}
    cell = a.result_dda('2023-03-31', False)
    assert cell.value is None and 'disclosed_EBITDA_statement_dates_unknown_in_restated_view' in cell.reasons


def test_restated_view_checks_every_row_read_and_passes_when_nothing_is_read(tmp_path):
    from marketdata.analytics.disclosed_values import older_than_statements
    cell = DisclosedValues({'schema_version': 1, 'version': 't', 'records': [record(tmp_path, '105')]}).for_period(
        'C', True, '2023-01-01', '2023-03-31', '2023-05-15', latest_only=True)
    assert older_than_statements(cell, []).value == 105  # nothing read, nothing to mix
    assert older_than_statements(cell, [('2023-04-01', 1), None]).value is None  # one origin not found
    assert older_than_statements(cell, [('2023-05-01', None)]).value is None  # no version: counted as a restatement


def unproved(vals, records=(), readings=(7,), judge=JUDGE):
    """A D&A da DFC vazia porque nenhuma leitura bate com a DVA; ``readings`` são a soma por código e a dos acumulados inteiros."""
    a = calculator(vals | {'dda_dfc_candidate': None}, records, judge); read = a.component
    empty = unavailable('line_only_in_another_accumulation_without_proof'); empty.reasons.add('known_DVA_DFC_scope_divergence')
    a.component = lambda name, end, ttm=False: empty if name == 'dda_dfc_candidate' else read(name, end, ttm)
    a.unproved_readings['dda_dfc_candidate', '2023-03-31', False] = [Cell(Decimal(str(v)), formula='leitura') for v in readings]
    a.engine.reconciliation_limit = lambda cells: Decimal('.01')
    return a


@pytest.mark.parametrize('disclosed, readings, value, source', [
    ('105', (7, 60), 5, 'DVA'),
    ('107.5', (7, 60), 7, 'DFC'),
    ('160', (7, 60), 60, 'DFC'),  # o divulgado escolhe também entre as duas leituras da DFC
    ('105', (7, 5.6), 5, 'DVA'),  # a segunda leitura também cabe, mas a DVA já coube: não fica ambíguo
    ('107', (7, 6.5), 7, 'DFC'),  # nem troca a soma por código que já coube
])
def test_the_disclosed_value_still_judges_an_empty_dfc_that_disagrees_with_the_dva(tmp_path, disclosed, readings, value, source):
    cell = unproved(values(), [record(tmp_path, disclosed)], readings).result_dda('2023-03-31', False)
    assert cell.value == value and cell.calculation['primary_source'] == source
    assert cell.calculation['disclosed_ebitda_judge']['selected'] == source


def test_an_empty_dfc_follows_the_same_path_as_the_divergent_value(tmp_path):
    use = JUDGE | {'no_match': 'use_disclosed'}
    for disclosed, judge in (('109', use), ('120', JUDGE), ('105', None)):
        records = [record(tmp_path, disclosed)]
        old, new = calculator(values(), records, judge).result_dda('2023-03-31', False), unproved(values(), records, judge=judge).result_dda('2023-03-31', False)
        assert new.value == old.value and new.reasons >= old.reasons
    assert 'line_only_in_another_accumulation_without_proof' in new.reasons


def test_the_separate_right_of_use_explains_an_empty_dfc():
    from marketdata.analytics.estimated_ebitda import estimate_dda
    a = unproved(values(dda_rou_candidate=2), readings=(9, 3))
    cell = a.result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['comparability'] == 'DFC_plus_separate_ROU_within_limit'
    policy = dict(version='t', source_priority=['dda_dva', 'dda_dfc_candidate'])
    estimated = estimate_dda(a, '2023-03-31', False, unavailable('outra_trava'), policy)
    assert estimated.value == 5 and estimated.calculation['secondary_source_checks'][0]['comparison'] == 'explained_by_separate_ROU'
    assert estimate_dda(unproved(values()), '2023-03-31', False, unavailable('outra_trava'), policy).reasons >= {'estimated_DDA_known_DVA_DFC_disagreement'}
