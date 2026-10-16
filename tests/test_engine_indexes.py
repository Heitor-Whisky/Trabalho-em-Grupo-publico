"""The indexed lookups of the accounting engine return the rows the full scans returned, in the same order."""
import json
import random
from types import SimpleNamespace

import polars as pl

from marketdata.analytics.accounting_basis import AccountingBasis, matching_rows, row_keys, rows_with_origins
from marketdata.services.analytical_contract import refresh_result_metadata


def _rows(n=600, seed=3):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        out.append({'canonical_id': f'id{rng.randrange(n // 2)}', 'company_id': rng.choice(['A', 'B']), 'consolidated': rng.choice([True, False]),
                    'statement_type': rng.choice(['DRE', 'DFC_MI', 'BPA', 'BPP']), 'account_code': rng.choice(['3.01', '3.11', '6.01', '1', '2.03']),
                    'account_name': rng.choice(['Receita', 'Lucro', 'Caixa Líquido', 'Ativo Total']),
                    'end_date': rng.choice(['2020-03-31', '2020-06-30', '2020-12-31'])})
    return out


def test_matching_rows_equals_the_full_scan():
    engine = SimpleNamespace(history=_rows())
    mappings = [{'statements': ['DRE'], 'code': '3.01', 'names': ['Receita']},
                {'statements': ['DRE', 'DFC_MI'], 'code': '3.11', 'names': ['Lucro', 'Receita']},
                {'statements': ('BPA',), 'code': '1', 'names': ['Ativo Total']},
                {'statements': ['DRE'], 'code': '9.99', 'names': ['Receita']},
                {'semantic_members': [{'company_id': '*', 'consolidated': True, 'statement': 'DRE', 'code': '3.01', 'description': 'Receita',
                                       'start': '2020-01-01', 'end': '2020-12-31', 'status': 'validated', 'source': 's', 'justification': 'j'},
                                      {'company_id': 'B', 'consolidated': False, 'statement': 'BPP', 'code': '2.03', 'description': 'Lucro',
                                       'start': '2020-01-01', 'end': '2020-06-30', 'status': 'validated', 'source': 's', 'justification': 'j'}]},
                {'semantic_members': []}]
    for mapping in mappings:
        expected = [r for r in engine.history if AccountingBasis.matches(r, mapping)]
        assert matching_rows(engine, 'history', mapping) == expected
        assert all(a is b for a, b in zip(matching_rows(engine, 'history', mapping), expected))
    engine.history = engine.history[:100]  # a new list rebuilds the index
    for mapping in mappings[:3]:
        assert matching_rows(engine, 'history', mapping) == [r for r in engine.history if AccountingBasis.matches(r, mapping)]


def test_rows_with_origins_and_row_keys_equal_the_scans():
    engine = SimpleNamespace(history=_rows(), rows=_rows(seed=9))
    for origins in [{'id1', 'id7', 'id99'}, ['id3', 'id3'], set(), {'absent'}]:
        expected = [r for r in engine.history if r['canonical_id'] in origins]
        got = rows_with_origins(engine, 'history', origins)
        assert len(got) == len(expected) and all(a is b for a, b in zip(got, expected))
    keys = row_keys(engine, 'rows')
    for statement in ['DRE', 'BPA']:
        for code in ['3.01', '1']:
            for labels in [{'Receita'}, {'Lucro', 'Ativo Total'}]:
                for end in ['2020-03-31', '2020-12-31']:
                    scan = any(r['statement_type'] == statement and r['account_code'] == code and r['account_name'] in labels and r['end_date'] == end
                               for r in engine.rows)
                    assert any((statement, code, label, end) in keys for label in labels) == scan


def _old_refresh(frame):
    output = frame.with_columns((pl.col('value') < 0).alias('negative_value_flag'))
    def accepted_vintage(text):
        return any(isinstance(h, dict) and h.get('hypothesis') == 'accepted_quarters_comparable_across_observation_vintages' for h in json.loads(text or '[]'))
    historical = pl.col('historical_series') if 'historical_series' in frame.columns else pl.lit(None, dtype=pl.String)
    return output.with_columns(pl.when(pl.col('hypotheses_json').map_elements(accepted_vintage, return_dtype=pl.Boolean).fill_null(False))
                               .then(pl.lit('accepted_quarters_at_original_observation_cutoffs')).otherwise(historical).alias('historical_series'))


def test_refresh_result_metadata_parses_only_candidates_with_the_same_result():
    accepted = json.dumps([{'hypothesis': 'accepted_quarters_comparable_across_observation_vintages'}])
    mention = json.dumps([{'hypothesis': 'other', 'note': 'accepted_quarters_comparable_across_observation_vintages'}])
    frame = pl.DataFrame({'value': [1.0, -2.0, 3.0, None, 5.0, 6.0],
                          'hypotheses_json': [accepted, mention, None, '', '[]', json.dumps(['accepted_quarters_comparable_across_observation_vintages'])],
                          'historical_series': ['x', None, 'y', None, 'z', 'w']})
    assert refresh_result_metadata(frame).equals(_old_refresh(frame))
    assert refresh_result_metadata(frame.drop('historical_series')).equals(_old_refresh(frame.drop('historical_series')))
    empty = frame.with_columns(pl.lit(None, dtype=pl.String).alias('hypotheses_json'))
    assert refresh_result_metadata(empty).equals(_old_refresh(empty))
