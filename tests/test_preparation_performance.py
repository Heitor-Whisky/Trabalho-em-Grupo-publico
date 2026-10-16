"""The faster preparation helpers return what the per-row versions returned."""
import numpy as np
import pandas as pd

from marketdata.services.estimation_preparation import _prior_count, _scope_column, _scopes


def _old_prior_count(d, rows, reference):
    count = pd.Series(np.nan, index=d.index)
    dates = {c: np.sort(s.to_numpy()) for c, s in d.loc[reference].groupby('company_id').signal_date}
    for c, g in d.loc[rows].groupby('company_id'):
        count.loc[g.index] = np.searchsorted(dates[c], g.signal_date.to_numpy(), side='left') if c in dates else 0
    return count


def test_prior_count_matches_the_per_company_search():
    rng = np.random.default_rng(7)
    n = 400
    d = pd.DataFrame({'company_id': rng.choice([f'C{i}' for i in range(15)], n),
                      'signal_date': pd.to_datetime('2013-03-31') + pd.to_timedelta(rng.integers(0, 50, n) * 91, unit='D')})
    for _ in range(5):
        rows = pd.Series(rng.random(n) < .7, index=d.index)
        reference = pd.Series(rng.random(n) < .5, index=d.index)
        pd.testing.assert_series_equal(_prior_count(d, rows, reference), _old_prior_count(d, rows, reference))
    # a company only among the rows counts zero earlier dates
    reference = d.company_id.ne('C0')
    pd.testing.assert_series_equal(_prior_count(d, d.company_id.eq('C0'), reference), _old_prior_count(d, d.company_id.eq('C0'), reference))


def test_prior_count_with_missing_dates_uses_the_original_path():
    d = pd.DataFrame({'company_id': ['A', 'A', 'B'], 'signal_date': pd.to_datetime(['2020-03-31', None, '2020-06-30'])})
    every = pd.Series(True, index=d.index)
    pd.testing.assert_series_equal(_prior_count(d, every, every), _old_prior_count(d, every, every))


def test_scope_column_matches_the_row_apply():
    m = pd.DataFrame({'accepted_series_source_scopes': [np.array(['True', None], dtype=object), [], None, np.array([], dtype=object), ['False', 'True'], None],
                      'source_consolidated': pd.array([None, True, False, None, None, None], dtype='boolean'),
                      'consolidated': [True, False, np.nan, 1.0, None, None]})
    assert _scope_column(m) == list(m.apply(_scopes, axis=1))
    without = m.drop(columns=['accepted_series_source_scopes', 'source_consolidated'])
    assert _scope_column(without) == list(without.apply(_scopes, axis=1))
