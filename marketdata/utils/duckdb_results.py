"""Results of DuckDB queries as Polars or Arrow, for DuckDB 1.x and 2.x.

DuckDB 2.0 removed ``pl()`` and ``arrow()`` from the connection returned by ``execute`` (relations from ``sql`` keep them);
the connection now has ``to_arrow_table()``. These helpers accept either object and return the same frame under both versions.
"""
import polars as pl


def to_arrow(result):
    """pyarrow.Table of an executed connection or a relation."""
    if hasattr(result, "to_arrow_table"):
        return result.to_arrow_table()
    table = result.arrow()
    return table.read_all() if hasattr(table, "read_all") else table


def to_polars(result) -> pl.DataFrame:
    """Polars frame of an executed connection or a relation."""
    if hasattr(result, "pl"):
        return result.pl()
    return pl.from_arrow(to_arrow(result))
