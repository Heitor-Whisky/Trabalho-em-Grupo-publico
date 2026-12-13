"""The tables the reader needs besides the panel, for any release: the class of each column, the cells known after their statement, and the days each symbol traded.

They came from scripts written for v17 (versionado/audits/instrumento_20261031/gerar_colunas_e_conhecimento.py and gerar_tickers_b3.py), which now call these functions. Each takes paths, so the same rule
serves v17 and a live release.
"""
from pathlib import Path
from typing import Iterable, Optional

import polars as pl

from marketdata.fundamentals.columns import classify

KEY = ["company_id", "reference_date", "variable"]
EQUITY_CHILDREN = ["equity_controlling", "equity_noncontrolling_gate"]
RIGHTS_BDI = ["10", "22"]  # subscription rights and warrants: KLBN11 was a debenture right in 2013, before the unit existed


def column_classes(lineage: Path, panel: Path) -> pl.DataFrame:
    """The class of every panel column, reading from the lineage which variables have an accounting cell."""
    variables = set(pl.scan_parquet(lineage).select("variable").unique().collect()["variable"].to_list())
    columns = list(pl.read_parquet_schema(panel))
    return pl.DataFrame({"coluna": columns, "classe": [classify(c, variables) for c in columns]})


def known_later(lineage: Path, documents: Path, substituted: Iterable[str] = (), extra: Optional[dict] = None) -> tuple:
    """Accounting cells known after the knowledge_date of their row, and the lineage documents missing from ``documents``.

    known_from is the latest of result_available_from and the filing date of each document of the cell. The second source does not depend on the availability column, so it finds what the column
    does not mark. equity_controlling and equity_noncontrolling_gate take the date of equity_total, because they come from it and their lineage does not cite the documents of that operand.
    ``substituted`` are document keys the lineage cites that ``documents`` no longer has (earlier versions replaced later); filed before their replacement, they do not limit a cell's date.
    ``extra`` ({document_key: filing_date}) are other documents the lineage cites that ``documents`` lacks, whose filing date does count: the replaced versions a live release found in
    the restated list (release.cited_documents). They are not reported missing.
    Returns (known, cells, missing): known has KEY and known_from, cells is every cell with a value.
    """
    lazy = pl.scan_parquet(lineage)
    variables = set(lazy.select("variable").unique().collect()["variable"].to_list())
    filed = pl.read_parquet(documents, columns=["document_key", "filing_date"]).with_columns(pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    if extra:
        more = pl.DataFrame({"document_key": list(extra), "filing_date": [str(v)[:10] for v in extra.values()]}, schema={"document_key": pl.String, "filing_date": pl.String})
        filed = pl.concat([filed.with_columns(pl.col("document_key").cast(pl.String)), more.filter(~pl.col("document_key").is_in(filed["document_key"].to_list()))])
    cells = (lazy.filter(pl.col("value").is_not_null()).select(*KEY, "knowledge_date", "result_available_from", "component_documents")
             .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("knowledge_date").cast(pl.String).str.slice(0, 10), pl.col("result_available_from").cast(pl.String).str.slice(0, 10)).collect())
    used = cells.select(*KEY, "component_documents").explode("component_documents").drop_nulls("component_documents").rename({"component_documents": "document_key"})
    joined = used.join(filed, on="document_key", how="left")
    missing = joined.filter(pl.col("filing_date").is_null() & ~pl.col("document_key").is_in(sorted(substituted)))["document_key"].unique()
    latest = joined.group_by(KEY).agg(pl.col("filing_date").max().alias("documents_filed"))
    known = (cells.join(latest, on=KEY, how="left").with_columns(pl.max_horizontal("knowledge_date", "result_available_from", "documents_filed").alias("known_from"))
             .filter(pl.col("known_from") > pl.col("knowledge_date")).select(*KEY, "known_from"))
    inherited = [known.filter(pl.col("variable").str.starts_with("equity_total")).with_columns(pl.col("variable").str.replace("equity_total", child, literal=True)) for child in EQUITY_CHILDREN]
    known = pl.concat([known, *inherited]).filter(pl.col("variable").is_in(sorted(variables))).group_by(KEY).agg(pl.col("known_from").max()).sort(KEY)
    return known, cells, missing


def symbol_dates(cotahist: str, symbols: Iterable[str]) -> pl.DataFrame:
    """First and last session of each symbol in COTAHIST, rights and warrants left out. A symbol without a trade is absent, and the reader treats it as undated."""
    return (pl.scan_parquet(cotahist).filter(pl.col("ticker").is_in(sorted(set(symbols))) & ~pl.col("bdi_code").is_in(RIGHTS_BDI))
            .group_by("ticker").agg(pl.col("date").min().alias("first_trade"), pl.col("date").max().alias("last_trade"), pl.len().alias("pregoes"))
            .sort("ticker").collect().with_columns(pl.col("first_trade").str.slice(0, 10), pl.col("last_trade").str.slice(0, 10)))
