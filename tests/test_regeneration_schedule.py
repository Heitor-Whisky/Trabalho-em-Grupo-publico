"""Memory scheduling of the regeneration: order and weights only, never the work itself."""
import json

import polars as pl
import pytest

from marketdata.services.derived_regeneration import _schedule, _TaskPeak
from marketdata.utils.code_identity import without_run_settings


def _accounts(tmp_path):
    path = tmp_path / 'accounts.parquet'
    pl.DataFrame({'company_id': ['A'] * 2 + ['B'] * 5 + ['C'] * 3}).write_parquet(path)
    return path


def test_without_budget_largest_companies_go_first(tmp_path):
    pending = [('A', 'a'), ('B', 'b'), ('C', 'c'), ('D', 'd')]
    ordered, weights, budget = _schedule({}, 'basic', _accounts(tmp_path), pending)
    assert [c for c, _ in ordered] == ['B', 'C', 'A', 'D'] and budget is None and weights == [0.0] * 4


def test_previous_task_peaks_are_the_weights(tmp_path):
    run = tmp_path / 'anterior'
    (run / 'basic').mkdir(parents=True)
    (run / 'basic' / 'regeneration_checkpoints.json').write_text(json.dumps({'A': {'task_peak_gb': 3.0}, 'B': {'task_peak_gb': 1.0}, 'C': {}}))
    cfg = {'memory_weights': str(run), 'memory_budget_gb': 4, 'memory_factor': 1000}
    ordered, weights, budget = _schedule(cfg, 'basic', _accounts(tmp_path), [('A', 'a'), ('B', 'b'), ('C', 'c')])
    # C has no recorded peak: memory_factor GB per million account rows (3 rows -> 0.003 GB)
    assert [c for c, _ in ordered] == ['A', 'B', 'C'] and weights == [3.0, 1.0, pytest.approx(0.003)] and budget == 4.0


def test_budget_needs_weights(tmp_path):
    with pytest.raises(ValueError):
        _schedule({'memory_budget_gb': 8}, 'basic', _accounts(tmp_path), [('A', 'a')])


def test_scheduling_settings_stay_out_of_the_run_identity():
    cfg = {'stages': [], 'workers': 4, 'memory_budget_gb': 10, 'memory_factor': 2, 'memory_weights': 'x'}
    assert without_run_settings(cfg) == {'stages': []}


def test_task_peak_measures_this_process():
    with _TaskPeak(interval=0.01) as peak:
        data = bytearray(50_000_000)
    del data
    assert peak.gb is None or peak.gb > 0.04
