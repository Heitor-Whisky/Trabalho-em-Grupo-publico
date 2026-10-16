"""Memory-aware submission of independent tasks to a process pool."""
from concurrent.futures import FIRST_COMPLETED, wait


def run_bounded(executor, function, tasks, weights=None, budget=None):
    """Run ``function(*task)`` for every task and yield ``(task, result)`` as each completes.

    With a ``budget`` (estimated peak GB), tasks go heaviest first and a task is submitted
    only while the summed weight of the running ones stays within it; one task always runs,
    and a lighter pending task may start while a heavier one waits. Without a budget every
    task is submitted at once, in the given order, and the pool's worker count bounds them.
    """
    queue = list(zip(tasks, weights if weights is not None else [0.0] * len(tasks)))
    if budget is not None:
        queue.sort(key=lambda item: -item[1])
    running = {}
    while queue or running:
        load = sum(weight for _, weight in running.values())
        i = 0
        while i < len(queue):
            task, weight = queue[i]
            if budget is None or not running or load + weight <= budget:
                running[executor.submit(function, *task)] = (task, weight)
                load += weight
                queue.pop(i)
            else:
                i += 1
        done, _ = wait(list(running), return_when=FIRST_COMPLETED)
        for job in done:
            task, _ = running.pop(job)
            yield task, job.result()


def parquet_uncompressed_gb(path):
    """Uncompressed size of a parquet file from its metadata (no data is read)."""
    import pyarrow.parquet as pq
    meta = pq.ParquetFile(path).metadata
    return sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups)) / 1e9


def parquet_uncompressed_gb_by(path, column):
    """Uncompressed size per value of ``column`` for files whose row groups each hold one value."""
    import pyarrow.parquet as pq
    meta = pq.ParquetFile(path).metadata
    sizes = {}
    for i in range(meta.num_row_groups):
        group = meta.row_group(i)
        index = next(j for j in range(group.num_columns) if group.column(j).path_in_schema == column)
        stats = group.column(index).statistics
        if stats is None or not stats.has_min_max or stats.min != stats.max:
            return None
        key = stats.min.decode() if isinstance(stats.min, bytes) else stats.min
        sizes[key] = sizes.get(key, 0) + group.total_byte_size / 1e9
    return sizes
