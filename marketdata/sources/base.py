"""Base downloader and parser interfaces with resiliency and telemetry."""

import abc
from datetime import datetime, timezone
import logging
from pathlib import Path
import random
import time
from typing import Any, Dict, Optional
import httpx

from marketdata.utils.files import atomic_write_bytes, compute_file_sha256, verify_zip_file

logger = logging.getLogger(__name__)


class DownloadResult:
    """Telemetry and status result of a download execution."""

    def __init__(
        self,
        url: str,
        destination: Path,
        success: bool,
        status_code: Optional[int] = None,
        file_size: int = 0,
        sha256: str = "",
        error_message: Optional[str] = None,
        already_cached: bool = False,
    ):
        self.url = url
        self.destination = destination
        self.success = success
        self.status_code = status_code
        self.file_size = file_size
        self.sha256 = sha256
        self.error_message = error_message
        self.already_cached = already_cached
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "url": self.url,
            "destination": str(self.destination),
            "success": self.success,
            "status_code": self.status_code,
            "file_size": self.file_size,
            "sha256": self.sha256,
            "error_message": self.error_message,
            "already_cached": self.already_cached,
            "timestamp": self.timestamp,
        }


class BaseDownloader:
    """Resilient HTTP file downloader with retries, exponential backoff, and integrity checks."""

    def __init__(
        self,
        timeout: int = 30,
        retries: int = 3,
        backoff_factor: float = 1.5,
        user_agent: str = "MarketData/1.0",
    ):
        self.timeout = timeout
        self.retries = retries
        self.backoff_factor = backoff_factor
        self.user_agent = user_agent

    def download_file(
        self,
        url: str,
        destination: Path,
        force: bool = False,
        is_zip: bool = False,
    ) -> DownloadResult:
        """Download file to destination atomically with retry and validation."""
        # 1. Check if already exists and is valid
        if not force and destination.exists() and destination.stat().st_size > 0:
            if not is_zip or verify_zip_file(destination):
                sha256 = compute_file_sha256(destination)
                size = destination.stat().st_size
                logger.debug("File already exists and is valid: %s", destination)
                return DownloadResult(
                    url=url,
                    destination=destination,
                    success=True,
                    status_code=200,
                    file_size=size,
                    sha256=sha256,
                    already_cached=True,
                )

        headers = {"User-Agent": self.user_agent}
        last_error = None
        status_code = None

        for attempt in range(1, self.retries + 1):
            try:
                logger.info("Downloading %s (attempt %d/%d)...", url, attempt, self.retries)
                with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                    resp = client.get(url, headers=headers)
                    status_code = resp.status_code

                    if resp.status_code == 200:
                        content = resp.content
                        if not content:
                            raise ValueError("Received empty response payload")

                        # Write atomically
                        atomic_write_bytes(destination, content)

                        # Verify ZIP if applicable
                        if is_zip and not verify_zip_file(destination):
                            destination.unlink(missing_ok=True)
                            raise ValueError("Downloaded ZIP file is corrupted")

                        sha256 = compute_file_sha256(destination)
                        size = destination.stat().st_size
                        logger.info("Successfully downloaded %s (%d bytes)", destination.name, size)
                        return DownloadResult(
                            url=url,
                            destination=destination,
                            success=True,
                            status_code=200,
                            file_size=size,
                            sha256=sha256,
                        )
                    elif resp.status_code == 404:
                        msg = f"Resource not found (HTTP 404): {url}"
                        logger.warning(msg)
                        return DownloadResult(
                            url=url,
                            destination=destination,
                            success=False,
                            status_code=404,
                            error_message=msg,
                        )
                    else:
                        resp.raise_for_status()

            except Exception as e:
                last_error = str(e)
                logger.warning("Attempt %d failed for %s: %s", attempt, url, e)
                if attempt < self.retries:
                    sleep_time = (self.backoff_factor ** attempt) + random.uniform(0.1, 0.5)
                    time.sleep(sleep_time)

        logger.error("Download failed permanently for %s: %s", url, last_error)
        return DownloadResult(
            url=url,
            destination=destination,
            success=False,
            status_code=status_code,
            error_message=last_error,
        )


class BaseParser(abc.ABC):
    """Abstract parser interface for extracting tabular data from raw files."""

    @abc.abstractmethod
    def parse(self, file_path: Path, **kwargs) -> Any:
        """Parse raw file and return structured table/dataframe."""
        pass
