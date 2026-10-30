"""Bronze ingestion layer: extracts raw CVM and B3 files into tabular bronze Parquet partitions."""

import logging
from pathlib import Path
from typing import List, Optional, Set
import polars as pl

from marketdata.utils.files import compute_file_sha256, atomic_write_parquet, find_source_files
from marketdata.config import AppConfig, load_config
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.sources.cvm.parser_cad import CadastralParser
from marketdata.sources.cvm.parser_fca import FCAParser
from marketdata.sources.cvm.parser_shares import SharesOutstandingParser
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser

logger = logging.getLogger(__name__)


class BronzePipeline:
    """Ingests raw files directly into tabular bronze Parquet with source lineage."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.cad_parser = CadastralParser()
        self.fca_parser = FCAParser()
        self.stmt_parser = FinancialStatementsParser()
        self.shares_parser = SharesOutstandingParser()
        self.cotahist_parser = CotahistParser()

    def process_cadastral(self, force: bool = False) -> Optional[Path]:
        """Ingest cad_cia_aberta.csv into bronze/cvm_cad.parquet."""
        raw_file = self.config.storage.raw_dir / "cvm" / "cad" / "cad_cia_aberta.csv"
        out_file = self.config.storage.bronze_dir / "cvm_cad.parquet"

        if not raw_file.exists():
            logger.warning("Raw cadastral file not found: %s", raw_file)
            return None

        df = self.cad_parser.parse(raw_file)
        if not df.is_empty():
            out_file.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_parquet(out_file, df)
            logger.info("Saved bronze cadastral to %s (%d rows)", out_file, len(df))
            return out_file
        return None

    def process_fca(self, force: bool = False) -> List[Path]:
        """Ingest all raw FCA files into bronze/cvm_fca/fca_{year}.parquet."""
        raw_dir = self.config.storage.raw_dir / "cvm" / "fca"
        bronze_dir = self.config.storage.bronze_dir / "cvm_fca"
        bronze_dir.mkdir(parents=True, exist_ok=True)

        outputs = []
        for raw_file in find_source_files(raw_dir, "fca_cia_aberta_*.zip"):
            out_file = (
                bronze_dir
                / f"{raw_file.stem}_{compute_file_sha256(raw_file)[:16]}.parquet"
            )
            df = self.fca_parser.parse(raw_file)
            if not df.is_empty():
                atomic_write_parquet(out_file, df)
                outputs.append(out_file)
                logger.info("Saved bronze FCA to %s (%d rows)", out_file, len(df))

        return outputs

    def process_statements(self, force: bool = False) -> List[Path]:
        """Ingest all raw DFP and ITR files into bronze/cvm_statements/{stem}.parquet."""
        bronze_dir = self.config.storage.bronze_dir / "cvm_statements"
        bronze_dir.mkdir(parents=True, exist_ok=True)

        outputs = []
        # Process DFP
        for raw_file in find_source_files(
            self.config.storage.raw_dir / "cvm" / "dfp", "dfp_cia_aberta_*.zip"
        ):
            out_file = (
                bronze_dir
                / f"{raw_file.stem}_{compute_file_sha256(raw_file)[:16]}.parquet"
            )
            df = self.stmt_parser.parse(raw_file)
            if not df.is_empty():
                atomic_write_parquet(out_file, df)
                outputs.append(out_file)
                logger.info("Saved bronze DFP to %s (%d rows)", out_file, len(df))

        # Process ITR
        for raw_file in find_source_files(
            self.config.storage.raw_dir / "cvm" / "itr", "itr_cia_aberta_*.zip"
        ):
            out_file = (
                bronze_dir
                / f"{raw_file.stem}_{compute_file_sha256(raw_file)[:16]}.parquet"
            )
            df = self.stmt_parser.parse(raw_file)
            if not df.is_empty():
                atomic_write_parquet(out_file, df)
                outputs.append(out_file)
                logger.info("Saved bronze ITR to %s (%d rows)", out_file, len(df))

        return outputs

    def process_shares(self, force: bool = False) -> List[Path]:
        """Ingest capital composition files into bronze/cvm_shares/{stem}.parquet."""
        bronze_dir = self.config.storage.bronze_dir / "cvm_shares"
        bronze_dir.mkdir(parents=True, exist_ok=True)

        outputs = []
        for raw_dir in [
            self.config.storage.raw_dir / "cvm" / "dfp",
            self.config.storage.raw_dir / "cvm" / "itr",
        ]:
            for raw_file in find_source_files(raw_dir, "*.zip"):
                out_file = (
                    bronze_dir
                    / f"shares_{raw_file.stem}_{compute_file_sha256(raw_file)[:16]}.parquet"
                )
                df = self.shares_parser.parse(raw_file)
                if not df.is_empty():
                    atomic_write_parquet(out_file, df)
                    outputs.append(out_file)
                    logger.info(
                        "Saved bronze shares to %s (%d rows)", out_file, len(df)
                    )

        return outputs

    def process_cotahist(
        self,
        tickers: Optional[Set[str]] = None,
        force: bool = False,
    ) -> List[Path]:
        """Ingest B3 COTAHIST files into bronze/b3_cotahist/{stem}.parquet."""
        raw_dir = self.config.storage.raw_dir / "b3" / "cotahist"
        bronze_dir = self.config.storage.bronze_dir / "b3_cotahist"
        bronze_dir.mkdir(parents=True, exist_ok=True)

        outputs = []
        for raw_file in find_source_files(raw_dir, "COTAHIST_*.ZIP"):
            out_file = (
                bronze_dir
                / f"{raw_file.stem}_{compute_file_sha256(raw_file)[:16]}.parquet"
            )
            count = self.cotahist_parser.parse_to_parquet(
                raw_file, out_file, tickers=tickers
            )
            if count:
                outputs.append(out_file)
                logger.info("Saved bronze COTAHIST to %s (%d rows)", out_file, count)

        return outputs

    def run_all(self, tickers: Optional[Set[str]] = None, force: bool = False) -> None:
        """Execute complete bronze extraction pipeline."""
        logger.info("Starting Bronze Pipeline execution...")
        self.process_cadastral(force=force)
        self.process_fca(force=force)
        self.process_statements(force=force)
        self.process_shares(force=force)
        self.process_cotahist(tickers=tickers, force=force)
        logger.info("Bronze Pipeline execution completed.")
