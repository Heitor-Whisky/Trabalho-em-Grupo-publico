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


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
def test_streamed_contract_writes_the_same_frame(tmp_path, mode):
    from marketdata.services.analytical_contract import apply_contract_to_parquet
    expected, expected_changes = apply_contract(frame(), contract(mode))
    rows, changes = apply_contract_to_parquet(frame(), contract(mode), tmp_path / 'out.parquet', rows=7)
    written = pl.read_parquet(tmp_path / 'out.parquet')
    assert rows == expected.height
    assert written.schema == expected.schema and written.equals(expected)
    assert changes.equals(expected_changes)


def test_streamed_contract_unifies_segment_schemas(tmp_path):
    from marketdata.services.analytical_contract import apply_contract_to_parquet
    # A column typed only in the second block of rows; null-only in the first.
    f = frame().with_columns(pl.when(pl.col('variable') == 'other').then(pl.lit('note')).otherwise(None).alias('extra_note'))
    expected, _ = apply_contract(f, contract('accepted_series_complete'))
    apply_contract_to_parquet(f, contract('accepted_series_complete'), tmp_path / 'out.parquet')
    assert pl.read_parquet(tmp_path / 'out.parquet').equals(expected)


@pytest.mark.parametrize('mode', ['accepted_observation_quarters', 'accepted_series_complete'])
@pytest.mark.parametrize('superseded', ['reference', 'embedded'])
def test_reference_lineage_keeps_values_and_every_reference_resolves(mode, superseded):
    from marketdata.services.analytical_contract import apply_contract, lineage_sha256
    # A first recipe reads flow_quarter, which the alias recipe rewrites later in the same pass; a
    # last one rewrites flow_ttm, already changed by the accepted quarters and read before by margin.
    base = contract(mode)
    base['recipes'] = ([{'variable': 'other', 'components': ['flow_quarter'], 'operation': 'alias', 'formula': 'copy'}]
                       + base['recipes']
                       + [{'variable': 'flow_ttm', 'components': ['revenue_ttm'], 'operation': 'alias', 'formula': 'revenue_as_flow'}])
    embedded, embedded_changes = apply_contract(frame(), base)
    reference_contract = base | {'lineage_mode': 'reference', 'superseded_lineage': superseded}
    referenced, referenced_changes = apply_contract(frame(), reference_contract)
    # Every value, reason and field other than the lineage text is unchanged.
    assert referenced.drop('calculation_json').equals(embedded.drop('calculation_json'))
    assert referenced_changes.equals(embedded_changes)
    final = {(r['company_id'], r['reference_date'], r['variable']): r['calculation_json'] for r in referenced.to_dicts()}
    original = {(r['company_id'], r['reference_date'], r['variable']): r['calculation_json'] for r in frame().to_dicts()}
    outputs = [r['variable'] for r in reference_contract['recipes']]
    kinds = {'component_reference': 0, 'component_embedded': 0, 'superseded_reference': 0, 'superseded_embedded': 0}
    for (company, date, variable), text in final.items():
        if not text or '"lineage_mode": "reference"' not in text:
            continue
        calc = json.loads(text)
        later = set(outputs[outputs.index(variable) + 1:])
        for c in calc['selected_components']:
            if 'calculation_json_sha256' in c:
                kinds['component_reference'] += 1
                assert c['calculation_json_sha256'] == lineage_sha256(final[(company, date, c['variable'])])
            else:  # embedded only when a later recipe rewrites the operand's row
                kinds['component_embedded'] += 1
                assert c['variable'] in later and 'calculation_json' in c
        previous = calc['superseded_recipe']
        if 'calculation_json_sha256' in previous:
            kinds['superseded_reference'] += 1
            assert superseded == 'reference'
            assert previous['calculation_json_sha256'] == lineage_sha256(original[(company, date, variable)])
        else:
            kinds['superseded_embedded'] += 1
            assert superseded == 'embedded' or previous['calculation_json'] != original[(company, date, variable)]
    assert kinds['component_reference'] and kinds['component_embedded']
    assert kinds['superseded_embedded'] and (kinds['superseded_reference'] or superseded == 'embedded')


def test_embedded_lineage_text_is_unchanged_by_the_reference_option():
    from marketdata.services.analytical_contract import apply_contract
    plain, _ = apply_contract(frame(), contract('accepted_observation_quarters'))
    explicit, _ = apply_contract(frame(), contract('accepted_observation_quarters') | {'lineage_mode': 'embedded'})
    assert plain.equals(explicit)
    with pytest.raises(ValueError, match='lineage_mode'):
        apply_contract(frame(), contract('accepted_observation_quarters') | {'lineage_mode': 'other'})
