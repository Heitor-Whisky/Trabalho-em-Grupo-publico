"""Official CVM Dados Abertos file downloader."""

import logging
from pathlib import Path
from typing import Dict, List, Optional

from marketdata.config import AppConfig, load_config
from marketdata.sources.base import BaseDownloader, DownloadResult

logger = logging.getLogger(__name__)


class CVMDownloader:
    """Downloader for CVM cadastral (CAD), FCA, DFP and ITR open data files."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.downloader = BaseDownloader(
            timeout=self.config.network.timeout,
            retries=self.config.network.retries,
            backoff_factor=self.config.network.backoff_factor,
            user_agent=self.config.network.user_agent,
        )

    def download_cad(self, force: bool = False) -> DownloadResult:
        """Download latest general registration file (cad_cia_aberta.csv)."""
        url = self.config.sources.cvm_cad_url
        dest = self.config.storage.raw_dir / "cvm" / "cad" / "cad_cia_aberta.csv"
        return self.downloader.download_file(url, dest, force=force, is_zip=False)

    def download_fca(self, year: int, force: bool = False) -> DownloadResult:
        """Download FCA cadastral form ZIP for a given year."""
        url = self.config.sources.cvm_fca_pattern.format(year=year)
        dest = self.config.storage.raw_dir / "cvm" / "fca" / f"fca_cia_aberta_{year}.zip"
        return self.downloader.download_file(url, dest, force=force, is_zip=True)

    def download_dfp(self, year: int, force: bool = False) -> DownloadResult:
        """Download DFP annual statements ZIP for a given year."""
        url = self.config.sources.cvm_dfp_pattern.format(year=year)
        dest = self.config.storage.raw_dir / "cvm" / "dfp" / f"dfp_cia_aberta_{year}.zip"
        return self.downloader.download_file(url, dest, force=force, is_zip=True)

    def download_itr(self, year: int, force: bool = False) -> DownloadResult:
        """Download ITR quarterly statements ZIP for a given year."""
        url = self.config.sources.cvm_itr_pattern.format(year=year)
        dest = self.config.storage.raw_dir / "cvm" / "itr" / f"itr_cia_aberta_{year}.zip"
        return self.downloader.download_file(url, dest, force=force, is_zip=True)

    def download_all(
        self,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        include_dfp: bool = True,
        include_itr: bool = True,
        include_fca: bool = True,
        force: bool = False,
    ) -> List[DownloadResult]:
        """Download CAD and all DFP, ITR, FCA files for the specified year range."""
        start = start_year or self.config.period.start_year
        end = end_year or self.config.period.end_year
        results: List[DownloadResult] = []

        logger.info("Downloading CVM registration dataset...")
        results.append(self.download_cad(force=force))

        for y in range(start, end + 1):
            if include_fca:
                results.append(self.download_fca(y, force=force))
            if include_dfp:
                results.append(self.download_dfp(y, force=force))
            if include_itr:
                results.append(self.download_itr(y, force=force))

        return results
