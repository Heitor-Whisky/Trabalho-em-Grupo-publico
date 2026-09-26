"""Official B3 COTAHIST historical quotation series downloader."""

import logging
from pathlib import Path
from typing import List, Optional

from marketdata.config import AppConfig, load_config
from marketdata.sources.base import BaseDownloader, DownloadResult

logger = logging.getLogger(__name__)


class B3Downloader:
    """Downloader for B3 COTAHIST yearly quotation zip files."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.downloader = BaseDownloader(
            timeout=self.config.network.timeout * 2,  # B3 files can be large (~80MB)
            retries=self.config.network.retries,
            backoff_factor=self.config.network.backoff_factor,
            user_agent=self.config.network.user_agent,
        )

    def download_year(self, year: int, force: bool = False) -> DownloadResult:
        """Download COTAHIST_A{year}.ZIP from B3 official server."""
        url = self.config.sources.b3_cotahist_pattern.format(year=year)
        dest = self.config.storage.raw_dir / "b3" / "cotahist" / f"COTAHIST_A{year}.ZIP"
        return self.downloader.download_file(url, dest, force=force, is_zip=True)

    def download_years(
        self,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        force: bool = False,
    ) -> List[DownloadResult]:
        """Download multiple years of COTAHIST series."""
        start = start_year or self.config.period.start_year
        end = end_year or self.config.period.end_year
        if start > end:
            raise ValueError("Invalid download year range")
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(
            max_workers=self.config.network.max_concurrent_downloads
        ) as executor:
            return list(
                executor.map(
                    lambda year: self.download_year(year, force=force),
                    range(start, end + 1),
                )
            )
