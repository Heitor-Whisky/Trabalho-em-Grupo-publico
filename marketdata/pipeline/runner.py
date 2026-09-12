"""Orchestrator for incremental update and data pipeline execution."""

import logging
from pathlib import Path
from typing import List, Optional, Set

from marketdata.config import AppConfig, load_config
from marketdata.pipeline.bronze import BronzePipeline
from marketdata.pipeline.gold import GoldPipeline
from marketdata.pipeline.silver import SilverPipeline
from marketdata.sources.b3.downloader import B3Downloader
from marketdata.sources.cvm.downloader import CVMDownloader

logger = logging.getLogger(__name__)


class PipelineRunner:
    """Orchestrates end-to-end incremental downloading, transformation and catalog updates."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.cvm_downloader = CVMDownloader(self.config)
        self.b3_downloader = B3Downloader(self.config)
        self.bronze = BronzePipeline(self.config)
        self.silver = SilverPipeline(self.config)
        self.gold = GoldPipeline(self.config)

    def download_cvm(self, year: Optional[int] = None, force: bool = False) -> None:
        """Download CVM open data files."""
        if year:
            self.cvm_downloader.download_cad(force=force)
            self.cvm_downloader.download_fca(year, force=force)
            self.cvm_downloader.download_dfp(year, force=force)
            self.cvm_downloader.download_itr(year, force=force)
        else:
            self.cvm_downloader.download_all(force=force)

    def download_b3(self, year: Optional[int] = None, force: bool = False) -> None:
        """Download B3 COTAHIST files."""
        if year:
            self.b3_downloader.download_year(year, force=force)
        else:
            self.b3_downloader.download_years(force=force)

    def update(
        self,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        tickers: Optional[Set[str]] = None,
        force_download: bool = False,
    ) -> None:
        """Incremental update: checks missing files, downloads, and runs bronze -> silver -> gold."""
        s_year = start_year or self.config.period.start_year
        e_year = end_year or self.config.period.end_year
        logger.info("Running incremental update for years %d to %d...", s_year, e_year)

        # 1. Download
        self.cvm_downloader.download_all(start_year=s_year, end_year=e_year, force=force_download)
        self.b3_downloader.download_years(start_year=s_year, end_year=e_year, force=force_download)

        # 2. Bronze
        self.bronze.run_all(tickers=tickers)

        # 3. Silver
        self.silver.run_all()

        # 4. Gold
        self.gold.run_all()

        logger.info("Incremental update successfully finished.")
