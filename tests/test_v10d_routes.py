"""v10d routes: D&A scope confirmed by the DFC, absence-based zeros, extended capex,
same-document growth and the as-restated statement order. All opt-in."""
from decimal import Decimal
from types import SimpleNamespace

from marketdata.analytics.advanced_indicators import AdvancedIndicators, unavailable
from marketdata.analytics.comparability_policy import ComparabilityPolicy, result_metadata
from marketdata.analytics.estimated_ebitda import estimate_dda
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from test_knowledge_quarters import M, docs, row

POLICY = {'enabled': True, 'version': 't', 'source': 'review'}


def dda_engine(values, policy=None, **dictionary):
    engine = SimpleNamespace(rows=[], tolerance=Decimal('.01'), observation={'company_id': 'C'})
    a = ResearchIndicators(engine, dict(components={}, dda_policy_source='CPC', **({'dda_dfc_confirmation': policy} if policy else {}), **dictionary))
    a.component = lambda name, end, ttm=False: Cell(Decimal(str(values[name])), formula=name) if values.get(name) is not None else unavailable('absent')
    return a


def construction_values(**kw):
    return dict(dda_dva=5, dva_own_construction=2, dva_gross=100, dva_retained=-5, dva_net=95, discontinued_profit=0, continuing_profit=10, net_profit=10, dda_dfc_candidate=5) | kw


def test_nonzero_own_construction_released_only_when_dfc_equals_dva():
    assert dda_engine(construction_values()).result_dda('2023-03-31', False).value is None
    cell = dda_engine(construction_values(), POLICY).result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['scope_assumption']['hypothesis'] == 'dva_dda_scope_confirmed_by_dfc_addback'
    for change in [dict(dda_dfc_candidate=4), dict(dda_dfc_candidate=None), dict(dva_own_construction=None)]:
        assert dda_engine(construction_values(**change), POLICY).result_dda('2023-03-31', False).value is None
    # Later statement checks still apply.
    assert dda_engine(construction_values(dva_net=90), POLICY).result_dda('2023-03-31', False).value is None


def metadata_engine():
    return SimpleNamespace(history=[], comparability_policy=ComparabilityPolicy(), scope_resolution=None)


def test_scope_assumption_labels_the_result_without_calling_it_an_estimate():
    cell = dda_engine(construction_values(), POLICY).result_dda('2023-03-31', False)
    meta = result_metadata(cell, metadata_engine())
    assert meta['evidence_class'] == 'scope_hypothesis' and meta['hypothesis_dependent']
    assert 'notes_review_of_capitalized_depreciation' in meta['pending_checks']


def source(cid, doc, code, name, start='2023-01-01', end='2023-03-31', statement='DFC_MI'):
    return dict(canonical_id=cid, document_key=doc, statement_type=statement, account_code=code, account_name=name, start_date=start, end_date=end)


ABSENCE = {'enabled': True, 'version': 't', 'hypothesis': 'no_intangible_capex_line_in_document_assumed_zero',
           'statements': ['DFC_MI'], 'prefix': '6.02.', 'pattern': 'intang|software'}


def capex_engine(rows, values, **dictionary):
    history = {r['canonical_id']: r for r in rows}
    engine = SimpleNamespace(rows=rows, history=rows, history_by_origin=history, tolerance=Decimal('.01'))
    a = AdvancedIndicators(engine, dict(components={}, **dictionary))
    a.component = lambda name, end, ttm=False: values.get(name) or unavailable('mapping_or_source_unavailable:' + name)
    return a


def ppe_cell(value=3):
    return Cell(Decimal(value), origins={'p'}, formula='ppe')


def test_intangible_zero_only_when_no_intangible_line_in_the_same_document_window():
    rows = [source('p', 'D', '6.02.01', 'Aquisição de imobilizado')]
    values = {'capex_ppe': ppe_cell()}
    assert capex_engine(rows, values).capex('2023-03-31', False)[0].value is None
    capex, _, intang = capex_engine(rows, values, capex_intangible_absence=ABSENCE).capex('2023-03-31', False)
    assert capex.value == 3 and intang.calculation['scope_assumption']['documents'] == ['D']
    # A comparative column of the same document does not count; the same window does.
    rows.append(source('i0', 'D', '6.02.02', 'Adições ao Intangível', '2022-01-01', '2022-03-31'))
    assert capex_engine(rows, values, capex_intangible_absence=ABSENCE).capex('2023-03-31', False)[0].value == 3
    rows.append(source('i1', 'D', '6.02.02', 'Adições ao Intangível'))
    assert capex_engine(rows, values, capex_intangible_absence=ABSENCE).capex('2023-03-31', False)[0].value is None


EXTENDED = {'enabled': True, 'absence': ABSENCE | {'hypothesis': 'no_extended_capex_line_in_document_assumed_zero', 'pattern': 'propriedade|biologic'}}


def test_extended_capex_is_separate_and_never_mixes_overlapping_lines():
    rows = [source('p', 'D', '6.02.01', 'Aquisição de imobilizado')]
    a = capex_engine(rows, {}, capex_extended=EXTENDED)
    main = ppe_cell(5)
    assert a.capex_extended('2023-03-31', False, main).value == 5
    a = capex_engine(rows, {'capex_extended_items': Cell(Decimal(2), origins={'x'})}, capex_extended=EXTENDED)
    assert a.capex_extended('2023-03-31', False, main).value == 7
    a = capex_engine(rows, {'capex_extended_combined': Cell(Decimal(9), origins={'y'})}, capex_extended=EXTENDED)
    assert a.capex_extended('2023-03-31', False, main).value is None
    assert a.capex_extended('2023-03-31', False, unavailable('absent')).value == 9
    rows.append(source('b', 'D', '6.02.05', 'Formação de ativo biológico'))
    assert capex_engine(rows, {}, capex_extended=EXTENDED).capex_extended('2023-03-31', False, main).value is None


def test_outside_lease_zero_only_without_any_lease_line_in_the_liabilities():
    rows = [source('d', 'B', '2.01.04', 'Empréstimos e Financiamentos', None, '2023-03-31', 'BPP')]
    values = {'debt_short': Cell(Decimal(10), origins={'d'}), 'debt_long': Cell(Decimal(0)), 'lease_inside_short': Cell(Decimal(1)),
              'lease_inside_long': Cell(Decimal(0)), 'cash': Cell(Decimal(2))}
    policy = {'enabled': True, 'version': 't', 'hypothesis': 'no_lease_line_outside_debt_in_document_assumed_zero', 'statements': ['BPP'],
              'prefix': '2.', 'exclude_prefixes': ['2.01.04', '2.02.01'], 'pattern': 'arrendament'}
    common = dict(restricted_cash_words=['restrit'], principal_debt_variant='with_leases')
    a = capex_engine(rows, values, lease_outside_absence=policy, **common)
    a.rules = {'cash': {'code': '1.01.01'}}
    out = a.stocks('2023-03-31')
    assert out['lease_total'].value == 1 and out['net_debt_without_leases'].value == 7
    rows.append(source('l', 'B', '2.01.05.02', 'Passivo de arrendamento', None, '2023-03-31', 'BPP'))
    a = capex_engine(rows, values, lease_outside_absence=policy, **common)
    a.rules = {'cash': {'code': '1.01.01'}}
    assert a.stocks('2023-03-31')['lease_total'].value is None


def test_same_document_growth_uses_the_observation_document_comparative():
    q2 = [row('2023-06-30', '2023-04-01', 30, '2023-08-01'), row('2022-06-30', '2022-04-01', 20, '2023-08-01', ref='2023-06-30')]
    later = [row('2023-06-30', '2023-04-01', 33, '2024-08-01', ref='2024-06-30')]
    rows = q2 + later
    pit = KnowledgeQuarters(rows, docs(rows), docs(rows)[0])
    assert pit.same_document(M, '2023-04-01', '2023-06-30').value == 30
    assert pit.same_document(M, '2022-04-01', '2022-06-30').value == 20
    assert pit.same_document(M, '2023-01-01', '2023-06-30').reasons == {'same_document_window_not_published'}
    restated = KnowledgeQuarters(rows, docs(rows), docs(rows)[0] | {'filing_date': '2026-01-01', 'vintage_mode': 'latest_known'})
    assert restated.same_document(M, '2023-04-01', '2023-06-30').value is None


def test_restated_prefers_later_statement_over_late_refiling_of_older_one():
    annual = dict(start='2011-01-01', end='2011-12-31')
    refiled = row(annual['end'], annual['start'], 207, '2014-09-03', 2)
    comparative = row(annual['end'], annual['start'], 198, '2013-03-28', ref='2012-12-31')
    rows = [refiled, comparative]
    obs = docs(rows)[1] | {'filing_date': '2026-01-01'}
    assert KnowledgeQuarters(rows, docs(rows), obs).reported(M, annual['start'], annual['end']).value == 207
    restated = KnowledgeQuarters(rows, docs(rows), obs | {'vintage_mode': 'latest_known'})
    assert restated.reported(M, annual['start'], annual['end']).value == 198


def retention_values(**kw):
    # DVA retains 7 but only 5 is D&A: other retentions block unless the DFC confirms.
    return construction_values(dva_own_construction=0, dva_retained=-7, dva_net=93) | kw


def test_other_dva_retentions_released_only_when_opted_in_and_dfc_equals_dva():
    assert dda_engine(retention_values()).result_dda('2023-03-31', False).value is None
    assert dda_engine(retention_values(), POLICY).result_dda('2023-03-31', False).value is None
    covered = POLICY | {'covers': ['other_retentions']}
    cell = dda_engine(retention_values(), covered).result_dda('2023-03-31', False)
    assert cell.value == 5
    meta = result_metadata(cell, metadata_engine())
    assert meta['evidence_class'] == 'scope_hypothesis'
    assert 'notes_review_of_other_DVA_retentions' in meta['pending_checks']
    for change in [dict(dda_dfc_candidate=4), dict(dda_dfc_candidate=None), dict(dva_retained=None)]:
        assert dda_engine(retention_values(**change), covered).result_dda('2023-03-31', False).value is None


ALTERNATIVES = {'dda_dfc_alternatives': ['single', ['single', 'rou_single']]}


def test_an_empty_dfc_that_disagrees_with_the_dva_in_every_reading_still_blocks():
    empty = unavailable('line_only_in_another_accumulation_without_proof'); empty.reasons.add('known_DVA_DFC_scope_divergence')
    base = construction_values(dva_own_construction=0, dda_dfc_candidate=None)
    assert dda_engine(base).result_dda('2023-03-31', False).value == 5  # vazia sem divergência conhecida: a DVA vale
    for extra, policy, value in ((dict(), {}, None), (dict(single=5), ALTERNATIVES, 5)):
        engine = dda_engine(base | extra, **policy); read = engine.component
        engine.component = lambda name, end, ttm=False: empty if name == 'dda_dfc_candidate' else read(name, end, ttm)
        engine.unproved_readings['dda_dfc_candidate', '2023-03-31', False] = [Cell(Decimal(7)), Cell(Decimal(9))]
        engine.engine.reconciliation_limit = lambda cells: Decimal('.01')
        cell = engine.result_dda('2023-03-31', False)
        assert cell.value == value and (value or 'known_DVA_DFC_scope_divergence' in cell.reasons)
        estimated = estimate_dda(engine, '2023-03-31', False, unavailable('outra_trava'), dict(version='t', source_priority=['dda_dva', 'dda_dfc_candidate']))
        assert estimated.value == value and (value or 'estimated_DDA_known_DVA_DFC_disagreement' in estimated.reasons)


def test_dfc_blocks_only_when_no_reading_agrees_with_dva():
    base = construction_values(dva_own_construction=0, dda_dfc_candidate=7)
    assert dda_engine(base).result_dda('2023-03-31', False).reasons >= {'known_DVA_DFC_scope_divergence'}
    cell = dda_engine(base | dict(single=5), **ALTERNATIVES).result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['comparability'] == 'DFC_alternative_reading_within_limit'
    assert cell.calculation['dfc_alternative_reading'] == {'agreeing': 'single', 'value': '5', 'divergent_main_reading': '7'}
    summed = dda_engine(base | dict(single=3, rou_single=2), **ALTERNATIVES).result_dda('2023-03-31', False)
    assert summed.value == 5 and summed.calculation['dfc_alternative_reading']['agreeing'] == 'single+rou_single'
    for other in [dict(single=4), dict(single=3), dict(single=None)]:
        assert dda_engine(base | other, **ALTERNATIVES).result_dda('2023-03-31', False).value is None


def test_confirmation_accepts_an_agreeing_alternative_reading():
    values = construction_values(dda_dfc_candidate=7, single=5)
    assert dda_engine(values, POLICY).result_dda('2023-03-31', False).value is None
    cell = dda_engine(values, POLICY, **ALTERNATIVES).result_dda('2023-03-31', False)
    assert cell.value == 5 and cell.calculation['scope_assumption']['dda_dfc_addback'] == '5'
