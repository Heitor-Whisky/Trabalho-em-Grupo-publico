"""Parser for CVM FCA securities (fca_cia_aberta_valor_mobiliario)."""

from datetime import datetime, timezone
import io
import logging
from pathlib import Path
from typing import Optional
import zipfile
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.dates import parse_date
from marketdata.utils.identifiers import (
    build_security_id,
    clean_cnpj,
    clean_ticker,
    extract_share_class,
)

logger = logging.getLogger(__name__)


class FCAParser(BaseParser):
    """Parses fca_cia_aberta_valor_mobiliario from FCA ZIP files into securities table."""

    def parse(self, file_path: Path, **kwargs) -> pl.DataFrame:
        if not file_path.exists():
            raise FileNotFoundError(f"FCA file not found: {file_path}")

        logger.info("Parsing CVM FCA file: %s", file_path)
        now_ts = datetime.now(timezone.utc).isoformat()
        source_file = file_path.name

        with zipfile.ZipFile(file_path, "r") as z:
            target_csv = [f for f in z.namelist() if "valor_mobiliario" in f.lower()]
            if not target_csv:
                logger.warning("No valor_mobiliario CSV found in %s", file_path)
                return pl.DataFrame()

            csv_name = target_csv[0]
            with z.open(csv_name) as f:
                content = f.read()

        df = pl.read_csv(
            io.BytesIO(content),
            separator=";",
            encoding="latin1",
            ignore_errors=False,
            infer_schema=False,
        )

        # Resolve registration using the filing itself, not the current CNPJ registry.
        with zipfile.ZipFile(file_path) as archive:
            root = file_path.stem + ".csv"
            if root in archive.namelist() and "ID_Documento" in df.columns:
                meta = pl.read_csv(
                    io.BytesIO(archive.read(root)),
                    separator=";",
                    encoding="latin1",
                    infer_schema=False,
                )
                meta = meta.select(
                    pl.col("ID_DOC").alias("ID_Documento"),
                    pl.col("CD_CVM").alias("filing_cvm"),
                    pl.col("DT_RECEB").alias("filing_date"),
                ).unique()
                df = df.join(meta, on="ID_Documento", how="left", validate="m:1")
        if "filing_cvm" not in df.columns:
            df = df.with_columns(
                pl.lit(None, dtype=pl.String).alias("filing_cvm"),
                pl.lit(None, dtype=pl.String).alias("filing_date"),
            )

        # Columns expected in FCA valor mobiliario:
        # CNPJ_Companhia, Data_Referencia, Codigo_Negociacao, Valor_Mobiliario,
        # Sigla_Classe_Acao_Preferencial, Segmento, Data_Inicio_Negociacao, Data_Fim_Negociacao
        req_cols = ["CNPJ_Companhia", "Codigo_Negociacao"]
        for c in req_cols:
            if c not in df.columns:
                logger.warning("Column %s missing in %s", c, file_path)
                return pl.DataFrame()

        # Clean and extract
        transformed = (
            df.select(
                [
                    pl.col("filing_cvm"),
                    pl.col("filing_date"),
                    pl.col("CNPJ_Companhia")
                    .cast(pl.Utf8)
                    .map_elements(clean_cnpj, return_dtype=pl.Utf8)
                    .alias("cnpj"),
                    pl.col("Codigo_Negociacao")
                    .cast(pl.Utf8)
                    .map_elements(clean_ticker, return_dtype=pl.Utf8)
                    .alias("ticker"),
                    (
                        pl.col("Valor_Mobiliario")
                        .cast(pl.Utf8)
                        .str.strip_chars()
                        .alias("security_type")
                        if "Valor_Mobiliario" in df.columns
                        else pl.lit(None, dtype=pl.Utf8).alias("security_type")
                    ),
                    (
                        pl.col("Segmento")
                        .cast(pl.Utf8)
                        .str.strip_chars()
                        .alias("listing_segment")
                        if "Segmento" in df.columns
                        else pl.lit(None, dtype=pl.Utf8).alias("listing_segment")
                    ),
                    (
                        pl.col("Data_Inicio_Negociacao")
                        .cast(pl.Utf8)
                        .map_elements(
                            lambda d: (
                                parse_date(d).isoformat() if parse_date(d) else None
                            ),
                            return_dtype=pl.Utf8,
                        )
                        .alias("start_date")
                        if "Data_Inicio_Negociacao" in df.columns
                        else pl.lit(None, dtype=pl.Utf8).alias("start_date")
                    ),
                    (
                        pl.col("Data_Fim_Negociacao")
                        .cast(pl.Utf8)
                        .map_elements(
                            lambda d: (
                                parse_date(d).isoformat() if parse_date(d) else None
                            ),
                            return_dtype=pl.Utf8,
                        )
                        .alias("end_date")
                        if "Data_Fim_Negociacao" in df.columns
                        else pl.lit(None, dtype=pl.Utf8).alias("end_date")
                    ),
                    pl.lit(None, dtype=pl.Utf8).alias("isin"),
                    pl.lit("CVM_FCA", dtype=pl.Utf8).alias("source"),
                    pl.lit(source_file, dtype=pl.Utf8).alias("source_file"),
                    pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
                ]
            )
            .filter(
                (pl.col("ticker").is_not_null())
                & (pl.col("ticker") != "")
                & (pl.col("ticker") != "-")
            )
            .with_columns(
                [
                    pl.col("ticker")
                    .map_elements(build_security_id, return_dtype=pl.Utf8)
                    .alias("security_id"),
                    pl.col("ticker")
                    .map_elements(extract_share_class, return_dtype=pl.Utf8)
                    .alias("share_class"),
                    pl.col("end_date").is_null().alias("active"),
                ]
            )
        )

        return transformed.unique(subset=["ticker", "cnpj", "start_date", "end_date"])
