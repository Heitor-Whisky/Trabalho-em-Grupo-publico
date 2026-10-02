"""apply_contract (one observation at a time) must equal the whole-frame reference."""
import json

import polars as pl
import pytest

from marketdata.services.analytical_contract import _apply_contract_whole, apply_contract

DATES = [('2021-12-31', '2022-03-01'), ('2022-03-31', '2022-05-01'), ('2022-06-30', '2022-08-01'),
         ('2022-09-30', '2022-11-01'), ('2022-12-31', '2023-03-01'), ('2023-06-30', '2023-08-01'),
         ('2023-09-30', '2023-11-01'), ('2023-12-31', '2024-03-01')]  # 2023-03-31 absent: prior gaps


def row(company, ref, known, variable, value, **kw):
    return dict(company_id=company, reference_date=ref, knowledge_date=known, observation_document=company + ref,
                consolidated=True, unit='BRL', comparability_policy_sha256='B1', variable=variable,
                value=None if value is None else float(value), value_decimal=None if value is None else str(value),
                reasons=[] if value is not None else ['missing_or_restricted_component'], formula='old',
                canonical_components=[ref], component_documents=[company + ref], hypothesis_dependent=False,
                hypotheses_json='[]', pending_checks=[], calculation_warnings=[],
                calculation_json=json.dumps({'route': variable, 'ref': ref, 'texto': 'ação − ç'}, ensure_ascii=False),
                evidence_class='reported', external_break_event_ids=[], **kw)


def frame():
    # Two blocks (like current + legacy engines), each ordered by date: keys are not contiguous.
    first, second = [], []
    for company in ['B', 'A']:
        for n, (ref, known) in enumerate(DATES):
            first += [row(company, ref, known, 'flow_quarter', [5, -10, 0, 30, 40, 7, None, 12][n]),
                      row(company, ref, known, 'flow_ttm', None),
                      row(company, ref, known, 'source_quarter', 100 + n)]
            second += [row(company, ref, known, 'revenue_ttm', [100, 90, 0, 110, 120, 130, 125, 140][n]),
                       row(company, ref, known, 'margin', None),
                       row(company, ref, known, 'other', n, result_available_from=None)]
    return pl.DataFrame(first + second, infer_schema_length=None)


def contract(mode):
    return {'schema_version': 1, 'version': 'test', 'accepted_quarters': {
        'schema_version': 1, 'version': 'accepted-v1', 'mode': mode,
        'flows': [{'quarter': 'flow_quarter', 'ttm': 'flow_ttm', 'kind': 'additive_flow'}]},
        # The recipe rewrites a quarterly part after the accepted quarters were read.
        'recipes': [{'variable': 'margin', 'components': ['flow_ttm', 'revenue_ttm'], 'operation': 'ratio', 'formula': 'flow/revenue'},
                    {'variable': 'flow_quarter', 'components': ['source_quarter'], 'operation': 'alias', 'formula': 'source'}],
        'cross_row_ratios': {'schema_version': 1, 'version': 'cross-v1', 'rules': [
            {'variable': 'revenue_ttm_yoy_panel', 'numerator': 'revenue_ttm', 'lag_quarters': 4},
            {'variable': 'flow_ttm_qoq', 'numerator': 'flow_ttm', 'lag_quarters': 1}]}}


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_per_observation_equals_whole_frame(mode):
    new, new_changes = apply_contract(frame(), contract(mode))
    old, old_changes = _apply_contract_whole(frame(), contract(mode))
    assert new.columns == old.columns and new.schema == old.schema
    assert new.equals(old) and new_changes.equals(old_changes)
    # The case is not trivial: accepted sums, recipe rewrites and cross-row gaps all occur.
    selected = new.filter(pl.col('calculation_route') == 'sum_four_accepted_observation_quarters')
    assert selected.height > 0
    assert new.filter(pl.col('variable') == 'flow_quarter')['formula'].unique().to_list() == ['source']
    reasons = {x for value in new.filter(pl.col('variable') == 'revenue_ttm_yoy_panel')['reasons'] for x in value}
    assert {'cross_row_prior_observation_absent', 'nonpositive_denominator'} <= reasons


def test_duplicate_key_still_fails():
    f = frame()
    with pytest.raises(ValueError, match='Duplicate analytical key'):
        apply_contract(pl.concat([f, f.head(1)]), contract('accepted_series_complete'))
