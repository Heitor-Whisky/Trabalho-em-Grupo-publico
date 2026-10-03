"""Memory-aware submission: heaviest first, within a budget, one task always running."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from marketdata.services.bounded_pool import run_bounded

state = {'load': 0.0, 'peak': 0.0, 'started': []}
lock = threading.Lock()


def work(name, weight):
    with lock:
        state['load'] += weight
        state['peak'] = max(state['peak'], state['load'])
        state['started'].append(name)
    time.sleep(0.02)
    with lock:
        state['load'] -= weight
    return name


def test_budget_bounds_concurrent_weight_and_runs_heaviest_first():
    state.update(load=0.0, peak=0.0, started=[])
    tasks = [('a', 1.0), ('b', 5.0), ('c', 2.0), ('d', 4.0), ('e', 9.0)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        done = [result for _, result in run_bounded(pool, work, tasks, [w for _, w in tasks], budget=6.0)]
    assert sorted(done) == ['a', 'b', 'c', 'd', 'e']
    assert state['started'][0] == 'e'  # the heaviest runs first, alone, even above the budget
    assert state['started'][1] == 'b'
    assert state['peak'] <= 9.0


def test_lighter_task_fills_the_budget_while_a_heavy_one_waits():
    state.update(load=0.0, peak=0.0, started=[])
    tasks = [('big', 5.0), ('mid', 4.0), ('small', 1.0)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(run_bounded(pool, work, tasks, [w for _, w in tasks], budget=6.0))
    assert state['started'][:2] == ['big', 'small'] and state['peak'] <= 6.0


def test_without_budget_submits_in_order():
    state.update(load=0.0, peak=0.0, started=[])
    tasks = [('a', 1.0), ('b', 5.0)]
    with ThreadPoolExecutor(max_workers=1) as pool:
        done = [task[0] for task, _ in run_bounded(pool, work, tasks)]
    assert state['started'] == ['a', 'b'] and done == ['a', 'b']
