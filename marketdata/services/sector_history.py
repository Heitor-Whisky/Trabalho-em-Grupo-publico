"""Point-in-time sector of activity and registry situation of each company from the history of the CVM FCA (Formulário Cadastral).

The research panel used the current registry sector (CAD), plus documented sectors by period for a few companies (company_periods).
The FCA of each year (fca_cia_aberta_<ano>.zip, CVM open data) carries, per version, the declared sector (Setor_Atividade), the
registry situation and the issuer situation; the main file gives the delivery date (DT_RECEB). ``sector_history`` builds one row
per FCA version with the date it became known, and ``sector_as_of`` attaches to each (company, date) the sector of the latest FCA
received up to that date (point in time: no later version is used for an earlier date). Since 13/12/2026 (task E9) the same
row also gives the name, the registry situation and the issuer situation of that FCA (``fca_name``, ``fca_registry_situation``,
``fca_issuer_situation``): the company as it was on the date, not as it is today.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Iterable

import polars as pl

from marketdata.utils.dates import date_expr


def _read(archive: zipfile.ZipFile, prefix: str) -> pl.DataFrame:
    name = next(n for n in archive.namelist() if n.startswith(prefix) and n.endswith(".csv"))
    return pl.read_csv(io.BytesIO(archive.read(name)), separator=";", encoding="latin1", infer_schema_length=0)


def sector_history(archives: Iterable[Path]) -> pl.DataFrame:
    """company_id, reference_date, version, received_date, sector, registry_situation, issuer_situation, name (one row per FCA version;
    name null when the archive has no Nome_Empresarial)."""
    frames = []
    for path in sorted(Path(p) for p in archives):
        year = path.stem.rsplit("_", 1)[-1]
        with zipfile.ZipFile(path) as archive:
            main = _read(archive, f"fca_cia_aberta_{year}")
            general = _read(archive, f"fca_cia_aberta_geral_{year}")
        main = main.select(pl.col("ID_DOC").alias("ID_Documento"), pl.col("DT_RECEB").alias("received_date"))
        frame = general.join(main, on="ID_Documento", how="left").select(
            (pl.lit("BR_CVM_") + pl.col("Codigo_CVM").str.zfill(6)).alias("company_id"),
            pl.col("Data_Referencia").alias("reference_date"), pl.col("Versao").cast(pl.Int64).alias("version"),
            pl.col("received_date"), pl.col("Setor_Atividade").str.strip_chars().alias("sector"),
            pl.col("Situacao_Registro_CVM").alias("registry_situation"), pl.col("Situacao_Emissor").alias("issuer_situation"),
            (pl.col("Nome_Empresarial").str.strip_chars() if "Nome_Empresarial" in general.columns else pl.lit(None, pl.String)).alias("name"),
            pl.lit(path.name).alias("source_file"))
        frames.append(frame)
    history = pl.concat(frames, how="diagonal").with_columns(
        pl.col("received_date").fill_null(pl.col("reference_date")).str.to_date("%Y-%m-%d", strict=False).alias("received_date"),
        pl.col("reference_date").str.to_date("%Y-%m-%d", strict=False))
    return history.unique(["company_id", "reference_date", "version"], keep="last").sort("company_id", "received_date", "reference_date", "version")


def sector_as_of(rows: pl.DataFrame, history: pl.DataFrame, date_column: str = "formation_date") -> pl.DataFrame:
    """Rows with fca_sector, fca_reference_date, fca_received_date, fca_issuer_situation, fca_registry_situation and fca_name of the latest
    FCA received up to the row's date."""
    left = rows.with_columns(date_expr(date_column, rows.schema[date_column]).alias("_asof")).sort("_asof")
    right = history.select("company_id", pl.col("received_date").alias("_asof"), pl.col("sector").alias("fca_sector"),
                           pl.col("reference_date").alias("fca_reference_date"), pl.col("received_date").alias("fca_received_date"),
                           pl.col("issuer_situation").alias("fca_issuer_situation"), pl.col("registry_situation").alias("fca_registry_situation"),
                           pl.col("name").alias("fca_name")).sort("_asof")
    return left.join_asof(right, on="_asof", by="company_id", strategy="backward").drop("_asof")
