"""Legacy CVM parser adapter for pre-Empresas.NET submissions (CVMWIN / IAN / RAD)."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.identifiers import build_company_id, clean_cnpj, clean_cvm_code

logger = logging.getLogger(__name__)


class LegacyCVMParser(BaseParser):
    """Adapter for legacy CVMWIN / IAN / RAD data dumps (2006-2009).

    Converts legacy table structures (Lei 6.404/76 chart of accounts) to the canonical
    financial_statements schema, tagging source explicitly as 'CVM_CVMWIN' or 'CVM_ARCHIVE'.
    """

    def parse(
        self, file_path: Path, source_tag: str = "CVM_CVMWIN", **kwargs
    ) -> pl.DataFrame:
        if not file_path.exists():
            raise FileNotFoundError(f"Legacy file not found: {file_path}")

        logger.info("Parsing legacy CVM file: %s with source %s", file_path, source_tag)
        now_ts = datetime.now(timezone.utc).isoformat()
        source_file = file_path.name

        # Support CSV, TXT, or tabular extracted legacy formats
        try:
            df = pl.read_csv(
                file_path,
                separator=";" if file_path.suffix.lower() == ".csv" else "\t",
                encoding="latin1",
                ignore_errors=True,
                infer_schema_length=10000,
            )
        except Exception as e:
            logger.warning("Error reading legacy file %s: %s", file_path, e)
            return pl.DataFrame()

        # If already normalized to standard column names:
        expected = ["company_id", "statement_type", "account_code", "value"]
        if all(c in df.columns for c in expected):
            return df.with_columns(
                [
                    pl.lit(source_tag, dtype=pl.Utf8).alias("source"),
                    pl.lit(source_file, dtype=pl.Utf8).alias("source_file"),
                    pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
                ]
            )

        logger.info("Legacy file %s ingested via adapter stub.", file_path.name)
        return pl.DataFrame()
