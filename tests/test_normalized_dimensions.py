from decimal import Decimal
import pytest
from marketdata.analytics.normalized_dimensions import normalize_dimension_rows
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from tests.test_knowledge_quarters import row, docs, M


def case(delta=0, **change):
    annual = row('2023-12-31', '2023-01-01', 3000000, '2024-03-01',
                 analytic_unit='BRL', value_original_canonical=Decimal(3000))
    nine = row('2023-09-30', '2023-01-01', 2000000, '2023-11-01',
               analytic_unit='BRL', value_original_canonical=Decimal(2000))
    direct = row('2023-12-31', '2023-10-01', 1000000+delta, '2024-03-01',
                 canonical_id='direct', document_key=annual['document_key'], scale='MILHAO',
                 analytic_unit='BRL', value_original_canonical=Decimal(1000000+delta)/1000000)
    direct.update(change)
    return [nine, annual, direct]


def result(rows):
    policy = ComparabilityPolicy(dict(schema_version=1, id='B', version='test',
        mode='continuity_hypothesis', conflict_search='local_structured_and_scoped_catalog',
        notes_review='only_explicit_catalog_scopes'))
    documents = docs(rows)
    observation = next(d for d in documents if d['reference_date']=='2023-12-31')
    return KnowledgeQuarters(rows, documents, observation, comparability_policy=policy).quarter(M,'2023-12-31')


def test_millions_and_thousands_already_in_reais_reconcile_without_rescaling():
    rows=case(); c=result(rows)
    assert c.value==1000000 and not c.reasons
    assert rows[2]['scale']=='MILHAO' and rows[2]['value_original_canonical']==1
    assert 'normalized_dimension_evidence' in c.calculation['inputs'][0]


@pytest.mark.parametrize('change', [dict(analytic_unit=None), dict(value_original_canonical=Decimal(2)), dict(currency='USD')])
def test_missing_or_conflicting_unit_proof_is_not_normalized(change):
    assert result(case(**change)).value is None


def test_real_value_conflict_is_not_fixed_by_unit_equivalence():
    rows=case()
    rows.append(dict(rows[-1],canonical_id='conflicting-same-window',scale='MIL',
                     analytic_value=Decimal(1400000),value_original_canonical=Decimal(1400)))
    c=result(rows)
    assert c.value is None and 'contemporaneous_candidates_disagree' in c.reasons


def test_own_restriction_survives_normalization():
    c=result(case(quality_status='documentary_restriction',analytic_value=None))
    assert c.value is None and 'documentary_restriction' in c.reasons


def test_homogeneous_source_rows_are_unchanged():
    rows=case()[:2]
    assert normalize_dimension_rows(rows) is rows


def test_later_direct_report_not_used_at_original_cut():
    rows=case(available_date='2024-04-01')
    c=result(rows)
    assert c.value==1000000 and 'direct' not in c.origins
    assert all('normalized_dimension_evidence' not in x for x in c.calculation.get('inputs',[]))


def test_normalized_legitimate_negative_and_zero():
    for v in [0, -1000000]:
        rows=case()
        rows[1].update(analytic_value=Decimal(2000000+v),value_original_canonical=Decimal(2000000+v)/1000)
        rows[2].update(analytic_value=Decimal(v),value_original_canonical=Decimal(v)/1000000)
        assert result(rows).value==v


def test_normalized_unit_propagates_to_other_concepts_in_ratios():
    from marketdata.analytics.advanced_indicators import ratio
    rows=case()
    denominator=dict(rows[2],canonical_id='denominator',account_code='y',account_name='Revenue',
                     scale='MIL',analytic_value=Decimal(2000000),value_original_canonical=Decimal(2000))
    rows.append(denominator)
    ds=docs(rows);obs=next(d for d in ds if d['reference_date']=='2023-12-31')
    e=KnowledgeQuarters(rows,ds,obs)
    a=e.reported(M,'2023-10-01','2023-12-31')
    b=e.reported(M|{'variable':'revenue','code':'y','names':['Revenue']},'2023-10-01','2023-12-31')
    assert ratio(a,b,'same_explicit_brl').value==Decimal('0.5')
