"""Confere que o pyarrow importa e que as bibliotecas que dependem dele leem e gravam Parquet no ambiente atual."""
import sys
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

import duckdb
import pandas as pd
import polars as pl
import streamlit

folder = Path(tempfile.mkdtemp())
path = folder / "t.parquet"
table = pa.table({"a": [1, 2, 3]})
pq.write_table(table, path)
print("python", sys.version.split()[0])
print("pyarrow", pa.__version__, "linhas", pq.read_table(path).num_rows, "soma", pc.sum(table["a"]).as_py(), "dataset", ds.dataset(path).count_rows())
print("polars", pl.__version__, pl.read_parquet(path).height, "| para arrow", pl.DataFrame({"x": [1]}).to_arrow().num_rows)
print("pandas", pd.__version__, pd.read_parquet(path).shape, "| engine pyarrow", pd.DataFrame({"x": [1]}).to_parquet(folder / "p.parquet") is None)
print("duckdb", duckdb.__version__, duckdb.sql(f"select sum(a) from read_parquet('{path.as_posix()}')").fetchall(),
      "| arrow", duckdb.sql("select 1 as x").to_arrow_table().num_rows)
print("streamlit", streamlit.__version__)
try:
    import lance
    print("lance", lance.__version__)
except Exception as exc:  # pacote do ambiente, não do projeto
    print("lance indisponível:", exc)
