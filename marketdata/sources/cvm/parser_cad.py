"""Parser for CVM cadastral information (cad_cia_aberta.csv)."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.identifiers import (
    build_company_id,
    clean_cnpj,
    clean_cvm_code,
    format_cnpj,
)

logger = logging.getLogger(__name__)


class CadastralParser(BaseParser):
    """Parses cad_cia_aberta.csv into normalized companies dataframe."""

    def parse(self, file_path: Path, **kwargs) -> pl.DataFrame:
        if not file_path.exists():
            raise FileNotFoundError(f"Cadastral file not found: {file_path}")

        logger.info("Parsing CVM cadastral file: %s", file_path)
        # CVM cad_cia_aberta.csv uses semicolon delimiter and Latin-1 encoding
        df = pl.read_csv(
            file_path,
            separator=";",
            encoding="latin1",
            ignore_errors=False,
            infer_schema=False,
            truncate_ragged_lines=False,
        )

        now_ts = datetime.now(timezone.utc).isoformat()
        source_file = file_path.name

        # Transform and map columns
        transformed = (
            df.select(
                [
                    pl.col("CD_CVM")
                    .cast(pl.Utf8)
                    .map_elements(clean_cvm_code, return_dtype=pl.Utf8)
                    .alias("cd_cvm"),
                    pl.col("CNPJ_CIA")
                    .cast(pl.Utf8)
                    .map_elements(clean_cnpj, return_dtype=pl.Utf8)
                    .alias("cnpj"),
                    pl.col("CNPJ_CIA")
                    .cast(pl.Utf8)
                    .map_elements(format_cnpj, return_dtype=pl.Utf8)
                    .alias("cnpj_formatted"),
                    pl.col("DENOM_SOCIAL")
                    .cast(pl.Utf8)
                    .str.strip_chars()
                    .alias("corporate_name"),
                    pl.col("DENOM_COMERC")
                    .cast(pl.Utf8)
                    .str.strip_chars()
                    .alias("trade_name"),
                    pl.col("SIT").cast(pl.Utf8).str.strip_chars().alias("status"),
                    pl.col("SETOR_ATIV")
                    .cast(pl.Utf8)
                    .str.strip_chars()
                    .alias("sector"),
                    pl.lit(None, dtype=pl.Utf8).alias("subsector"),
                    pl.col("CATEG_REG")
                    .cast(pl.Utf8)
                    .str.strip_chars()
                    .alias("segment"),
                    pl.lit("BRA", dtype=pl.Utf8).alias("country"),
                    pl.lit("CVM_CAD", dtype=pl.Utf8).alias("source"),
                    pl.lit(source_file, dtype=pl.Utf8).alias("source_file"),
                    pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
                ]
            )
            .with_columns(
                [
                    pl.struct(["cd_cvm", "cnpj"])
                    .map_elements(
                        lambda s: build_company_id(s["cd_cvm"], s["cnpj"]),
                        return_dtype=pl.Utf8,
                    )
                    .alias("company_id")
                ]
            )
            .select(
                [
                    "company_id",
                    "cnpj",
                    "cnpj_formatted",
                    "cd_cvm",
                    "corporate_name",
                    "trade_name",
                    "status",
                    "sector",
                    "subsector",
                    "segment",
                    "country",
                    "source",
                    "source_file",
                    "ingestion_timestamp",
                ]
            )
        )

        # Filter invalid rows (require at least cd_cvm or cnpj)
        transformed = transformed.filter(
            (pl.col("cd_cvm") != "") | (pl.col("cnpj") != "")
        ).unique(subset=["company_id"])

        logger.info("Parsed %d unique companies from %s", len(transformed), source_file)
        return transformed
