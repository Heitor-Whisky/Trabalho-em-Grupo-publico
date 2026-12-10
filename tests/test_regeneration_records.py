"""The current stage gathers a company's records in frames as they come out of the engine (derived_regeneration._Records): the same frame and
the same file as the whole list of dicts (_frame_from_rows), with less memory."""
import json
import random

import polars as pl
import pytest

from marketdata.services.analytical_contract import _frame_from_rows
from marketdata.services.derived_regeneration import _Records, _save_partition


def records(n, seed):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        r = {"company_id": "X", "reference_date": f"{2000 + i // 400}-{(i // 100) % 4 * 3 + 3:02d}-30", "variable": f"v{i % 100}",
             "value": None if rng.random() < .2 else rng.random() * 1e6, "reasons": [] if rng.random() < .5 else ["a", "b"],
             "calculation_json": json.dumps({"i": i, "ç": "ação"}, ensure_ascii=False)}
        if i > 5000:
            r["late_column"] = rng.choice([None, "x"])  # a column only the later chunks have (the concat is diagonal)
        if i % 7 == 0:
            r.pop("value")  # missing in some records of every chunk
        if 4096 <= i < 4200:
            r["value"] = None  # a chunk whose first rows are null
        out.append(r)
    return out


@pytest.mark.parametrize("chunk_bytes", [64 * 2**20, 20_000])  # the second cuts the frames by the lineage text, every ~600 rows
@pytest.mark.parametrize("n", [1, 5, 4095, 4096, 4097, 8192, 9001])
def test_records_build_the_frame_of_the_whole_list(tmp_path, n, chunk_bytes):
    expected = _frame_from_rows(records(n, n))
    gathered = _Records(chunk_bytes=chunk_bytes)
    rng, rest = random.Random(n), records(n, n)
    while rest:
        k = rng.randint(1, 700)  # one observation at a time, of any size
        gathered.extend(rest[:k])
        del rest[:k]
    got = gathered.frame()
    assert got.schema == expected.schema and got.equals(expected)
    full = _Records(chunk_bytes=chunk_bytes)
    full.extend(records(n, n))
    assert _save_partition(tmp_path / "a.parquet", records(n, n), "X") == _save_partition(tmp_path / "b.parquet", full, "X") == n
    a, b = pl.read_parquet(tmp_path / "a.parquet"), pl.read_parquet(tmp_path / "b.parquet")
    assert a.schema == b.schema and a.equals(b)
    import pyarrow.parquet as pq
    assert pq.read_schema(tmp_path / "a.parquet") == pq.read_schema(tmp_path / "b.parquet")


def test_empty_records_are_the_empty_frame():
    assert _Records().frame().equals(_frame_from_rows([]))


def test_control_index_gives_the_entries_of_the_whole_dict():
    from marketdata.services.quarterly_research import ControlIndex
    frame = pl.DataFrame({"canonical_id": ["a", "b", "a", None, "c"], "raw_analytic_value": [1.0, 2.0, 3.0, 4.0, None],
                          "raw_quality_status": ["x", "y", "z", "w", "v"], "treatment_timeline": ['[{"k": 1}]', None, "[]", "[]", '[{"ç": 2}]']})
    whole = {r["canonical_id"]: r for r in frame.to_dicts()}
    index = ControlIndex(frame)
    assert index and not ControlIndex(frame.head(0))
    for ids in (["a", "b"], ["c", "zz"], [None, "a"], [], ["a", "a", "b", None, "c"]):
        assert index.for_ids(iter(ids)) == {i: whole[i] for i in ids if i in whole}
