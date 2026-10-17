"""v12 operand-level scope: in the listed windows only, a consolidated observation reads the individual of the same document."""
import json

import pytest

from marketdata.analytics.comparability_policy import result_metadata
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.scope_policy import ScopePolicy
from tests.test_knowledge_quarters import M, row
from tests.test_scope_policy import inventory

SETTINGS = {'schema_version': 1, 'version': 'test-operand-v1', 'mode': 'individual_if_no_consolidated_at_period'}
WINDOW = {'exercise_order': 'PENÚLTIMO', 'start_date': '2023-01-01', 'end_date': '2023-03-31', 'statements': 'DRE:7'}


def rows(comparative_consolidated=None, status='restricted'):
    """1T24 document: current window consolidated and individual; the 2023 comparative consolidated is a zero template."""
    ref, receipt = '2024-03-31', '2024-05-08'
    def r(start, end, value, consolidated, order, **kw):
        tag = 'con' if consolidated else 'ind'
        return row(end, start, value, receipt, ref=ref, consolidated=consolidated, exercise_order=order,
                   canonical_id=f'{tag}|{start}|{end}', **kw)
    return [r('2024-01-01', '2024-03-31', 30, True, 'ÚLTIMO'), r('2024-01-01', '2024-03-31', 28, False, 'ÚLTIMO'),
            r('2023-01-01', '2023-03-31', comparative_consolidated, True, 'PENÚLTIMO', quality_status=status),
            r('2023-01-01', '2023-03-31', 25, False, 'PENÚLTIMO')]


def policy(key, evidence_date='2024-05-08', **extra):
    return ScopePolicy({**SETTINGS, 'operand_level_individual_equivalent': [
        {'document_key': key, 'company_id': 'C', 'evidence_available_date': evidence_date, 'restricted_windows': [WINDOW],
         'equivalence': 'equivalente', 'basis': 'controladas constituídas em 2024', 'evidence': {'source_url': 'u', 'source_sha256': 's'}, **extra}]})


def engine(data, scope_policy, consolidated=True):
    d = inventory(data)
    return KnowledgeQuarters(data, d, d[0], consolidated=consolidated, scope_policy=scope_policy)


def test_listed_window_reads_the_individual_with_the_label():
    data = rows()
    off = engine(data, ScopePolicy(SETTINGS))
    assert off.quarter(M, '2023-03-31').value is None
    e = engine(data, policy(data[0]['document_key']))
    cell = e.quarter(M, '2023-03-31')
    assert cell.value == 25 and cell.origins == {'ind|2023-01-01|2023-03-31'}
    assumption = cell.calculation['scope_assumption']
    assert assumption['hypothesis'] == 'scope_operand_individual_equivalent' and assumption['documents'] == [data[0]['document_key']]
    metadata = result_metadata(cell, e)
    assert metadata['hypothesis_dependent'] and 'scope_operand_individual_equivalent' in metadata['hypotheses_json']
    assert 'scope_operand_individual_equivalent' in metadata['calculation_warnings'] and metadata['evidence_class'] == 'scope_hypothesis'
    current = e.quarter(M, '2024-03-31')
    assert current.value == 30 and 'scope_assumption' not in current.calculation
    assert e.scope_operand_log == [{'document_key': data[0]['document_key'], 'window': {k: WINDOW[k] for k in WINDOW},
                                    'status': 'substituted', 'replaced_consolidated': 1, 'individual_rows': 1}]


def test_no_substitution_before_the_evidence_or_outside_the_consolidated_scope():
    data = rows()
    late = engine(data, policy(data[0]['document_key'], evidence_date='2024-05-09'))
    assert late.quarter(M, '2023-03-31').value is None and late.scope_operand_log == []
    individual = engine(data, policy(data[0]['document_key']), consolidated=False)
    cell = individual.quarter(M, '2023-03-31')
    assert cell.value == 25 and 'scope_assumption' not in cell.calculation


def test_available_nonzero_consolidated_window_is_never_replaced():
    data = rows(comparative_consolidated=40, status='available')
    e = engine(data, policy(data[0]['document_key']))
    assert e.quarter(M, '2023-03-31').value == 40
    assert e.scope_operand_log[0]['status'] == 'refused' and e.scope_operand_log[0]['reason'] == 'consolidated_window_has_available_nonzero_value'


def test_other_documents_and_windows_are_untouched():
    data = rows()
    other = engine(data, policy('outro|documento'))
    assert other.quarter(M, '2023-03-31').value is None and other.scope_operand_log == []


def test_digest_changes_and_validation():
    data = rows()
    assert policy(data[0]['document_key']).digest != ScopePolicy(SETTINGS).digest
    good = {'document_key': 'k', 'company_id': 'C', 'evidence_available_date': '2024-05-08', 'restricted_windows': [WINDOW], 'equivalence': 'equivalente'}
    for bad in ({**good, 'equivalence': 'parcial'}, {**good, 'restricted_windows': []}, {**good, 'evidence_available_date': '2024-5-8'},
                {**good, 'restricted_windows': [{**WINDOW, 'end_date': None}]}, {**good, 'company_id': None}):
        with pytest.raises(ValueError):
            ScopePolicy({**SETTINGS, 'operand_level_individual_equivalent': [bad]})
    with pytest.raises(ValueError):
        ScopePolicy({**SETTINGS, 'operand_level_individual_equivalent': [good, good]})
    assert json.loads(json.dumps(ScopePolicy({**SETTINGS, 'operand_level_individual_equivalent': [good]}).settings))


def test_individual_label_of_the_total_is_accepted_with_a_unified_signature():
    total = {"variable": "net", "kind": "flow", "statements": ["DRE"], "code": "3.11", "names": ["Lucro/Prejuízo Consolidado do Período"]}
    data = [dict(r, account_code="3.11", account_name="Lucro/Prejuízo Consolidado do Período" if r["consolidated"] else "Lucro/Prejuízo do Período")
            for r in rows()]
    e = engine(data, policy(data[0]["document_key"]))
    cell = e.quarter(total, "2023-03-31")
    assert cell.value == 25 and not cell.reasons
    assert {s[2] for s in cell.signatures} == {"Lucro/Prejuízo Consolidado do Período"}
    assert engine(data, ScopePolicy(SETTINGS)).quarter(total, "2023-03-31").value is None


def boa_safra_like(individual_q1):
    """Consolidation starts in 2T22: the 1T23 comparative 1T22 is a zero template; quarters 2T22-4T22 are consolidated."""
    def r(ref, receipt, start, end, value, consolidated=True, order='ÚLTIMO', **kw):
        tag = 'con' if consolidated else 'ind'
        return row(end, start, value, receipt, ref=ref, consolidated=consolidated, exercise_order=order,
                   canonical_id=f'{ref}|{tag}|{start}|{end}', **kw)
    return [r('2022-06-30', '2022-08-10', '2022-04-01', '2022-06-30', 10), r('2022-06-30', '2022-08-10', '2022-01-01', '2022-06-30', 15),
            r('2022-09-30', '2022-11-10', '2022-07-01', '2022-09-30', 20), r('2022-09-30', '2022-11-10', '2022-01-01', '2022-09-30', 35),
            r('2022-12-31', '2023-03-20', '2022-01-01', '2022-12-31', 60),
            r('2023-03-31', '2023-05-10', '2023-01-01', '2023-03-31', 30),
            r('2023-03-31', '2023-05-10', '2022-01-01', '2022-03-31', None, order='PENÚLTIMO', quality_status='restricted'),
            r('2023-03-31', '2023-05-10', '2022-01-01', '2022-03-31', individual_q1, consolidated=False, order='PENÚLTIMO')]


@pytest.mark.parametrize('individual_q1, expected, rejected', [(8, 85, True), (5, 85, False)])
def test_operand_scope_route_never_invalidates_a_consolidated_route(individual_q1, expected, rejected):
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    data = boa_safra_like(individual_q1)
    d = inventory(data)
    obs = next(x for x in d if x['reference_date'] == '2023-03-31')
    policy_b = ComparabilityPolicy({'schema_version': 1, 'id': 'B', 'version': 't', 'mode': 'continuity_hypothesis',
                                    'conflict_search': 'local_structured_and_scoped_catalog', 'notes_review': 'only_explicit_catalog_scopes'})
    key = obs['document_key']
    w = {'exercise_order': 'PENÚLTIMO', 'start_date': '2022-01-01', 'end_date': '2022-03-31', 'statements': 'DRE:7'}
    scope = ScopePolicy({**SETTINGS, 'operand_level_individual_equivalent': [
        {'document_key': key, 'company_id': 'C', 'evidence_available_date': '2023-05-10', 'restricted_windows': [w], 'equivalence': 'equivalente'}]})
    before = KnowledgeQuarters(data, d, obs, comparability_policy=policy_b, scope_policy=ScopePolicy(SETTINGS)).ttm(M, '2023-03-31')
    assert before.value == expected
    e = KnowledgeQuarters(data, d, obs, comparability_policy=policy_b, scope_policy=scope)
    cell = e.ttm(M, '2023-03-31')
    assert cell.value == expected and not cell.reasons
    assert bool(cell.calculation.get('rejected_scope_operand_alternatives')) is rejected
    metadata = result_metadata(cell, e)
    assert ('scope_operand_route_contradicted_by_consolidated_route' in metadata['calculation_warnings']) is rejected
    assert 'scope_operand_individual_equivalent' not in metadata['hypotheses_json']
