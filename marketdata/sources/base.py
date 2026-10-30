"""HTTP downloads with immutable snapshots and validation before publication."""

import abc
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import random
import shutil
import tempfile
import time
import httpx
from marketdata.utils.files import (
    HISTORY_FOLDER,
    REJECTED_FOLDER,
    atomic_write_bytes,
    compute_file_sha256,
    verify_zip_file,
)

logger = logging.getLogger(__name__)


class DownloadResult:
    def __init__(
        self,
        url,
        destination,
        success,
        status_code=None,
        file_size=0,
        sha256="",
        error_message=None,
        already_cached=False,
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

    def to_dict(self):
        return {**vars(self), "destination": str(self.destination)}


class BaseDownloader:
    def __init__(
        self, timeout=30, retries=3, backoff_factor=1.5, user_agent="MarketData/2.0"
    ):
        self.timeout = timeout
        self.retries = retries
        self.backoff_factor = backoff_factor
        self.user_agent = user_agent

    def download_file(self, url, destination, force=False, is_zip=False, content_validator=None):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        manifest = destination.with_suffix(destination.suffix + ".download.json")
        try:
            metadata = json.loads(manifest.read_text()) if manifest.exists() else {}
        except (ValueError, OSError):
            logger.warning("Unreadable download manifest %s; refreshing", manifest)
            metadata = {}
        headers = {"User-Agent": self.user_agent}
        valid = (
            destination.exists()
            and destination.stat().st_size > 0
            and (not is_zip or verify_zip_file(destination))
        )
        cached_validation = content_validator(destination) if valid and content_validator else None
        if cached_validation:
            # Same rule as the local readers: a usable package with issues stays in use, flagged 'partial'.
            valid = cached_validation['usable']
        if (
            valid
            and metadata.get("sha256")
            and compute_file_sha256(destination) != metadata["sha256"]
        ):
            valid = False
        if not force and valid:
            for key, header in [
                ("etag", "If-None-Match"),
                ("last_modified", "If-Modified-Since"),
            ]:
                if metadata.get(key):
                    headers[header] = metadata[key]
        error = None
        status = None
        content_validation = None
        rejected_path = None
        for attempt in range(self.retries):
            temporary = None
            content_validation = None
            try:
                with httpx.Client(
                    timeout=self.timeout, follow_redirects=True
                ) as client:
                    with client.stream("GET", url, headers=headers) as response:
                        status = response.status_code
                        if status == 304 and valid:
                            result = DownloadResult(
                                url,
                                destination,
                                True,
                                304,
                                destination.stat().st_size,
                                compute_file_sha256(destination),
                                already_cached=True,
                            )
                            if cached_validation:result.content_validation=cached_validation
                            return result
                        if status == 404:
                            return DownloadResult(
                                url,
                                destination,
                                False,
                                404,
                                error_message="Resource not found",
                            )
                        response.raise_for_status()
                        with tempfile.NamedTemporaryFile(
                            dir=destination.parent, delete=False, suffix=".partial"
                        ) as f:
                            temporary = Path(f.name)
                            for chunk in response.iter_bytes(1024 * 1024):
                                f.write(chunk)
                        if temporary.stat().st_size == 0:
                            raise ValueError("Empty response")
                        if is_zip:
                            if not verify_zip_file(temporary):
                                raise ValueError("Corrupt ZIP")
                        else:
                            with temporary.open("r", encoding="latin1") as f:
                                header = f.readline()
                                first_record = f.readline()
                            if (
                                not first_record.strip()
                                or ";" not in header
                                or "CNPJ" not in header
                            ):
                                raise ValueError("Unexpected CSV content")
                        if content_validator:
                            content_validation = content_validator(temporary)
                            if not content_validation['usable']:
                                raise ValueError('CVM content rejected: ' + '; '.join(content_validation['issues']))
                            if content_validation['status'] != 'valid' and valid and cached_validation and cached_validation['status'] == 'valid':
                                raise ValueError('CVM partial package does not replace a valid cache: ' + '; '.join(content_validation['issues']))
                        new_hash = compute_file_sha256(temporary)
                        if valid:
                            old_hash = compute_file_sha256(destination)
                            archive = (
                                destination.parent
                                / HISTORY_FOLDER
                                / old_hash
                                / destination.name
                            )
                            if old_hash != new_hash and not archive.exists():
                                archive.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(destination, archive)
                        temporary.replace(destination)
                        temporary = None
                        result = DownloadResult(
                            url,
                            destination,
                            True,
                            status,
                            destination.stat().st_size,
                            new_hash,
                        )
                        if content_validation:
                            result.content_validation = content_validation
                        atomic_write_bytes(
                            manifest,
                            json.dumps(
                                {
                                    **result.to_dict(),
                                    "etag": response.headers.get("etag"),
                                    "last_modified": response.headers.get(
                                        "last-modified"
                                    ),
                                }
                            ).encode(),
                        )
                        logger.info("Downloaded %s sha256=%s", destination, new_hash)
                        return result
            except Exception as exc:
                error = str(exc)
                if content_validator and temporary and temporary.exists():
                    # Preserve a rejected response, never publish it over a valid cache.
                    rejected = destination.parent / REJECTED_FOLDER / compute_file_sha256(temporary) / destination.name
                    rejected.parent.mkdir(parents=True, exist_ok=True)
                    if not rejected.exists():shutil.copy2(temporary, rejected)
                    atomic_write_bytes(rejected.with_suffix('.validation.json'),json.dumps({
                        'url':url,'error':error,'validation':content_validation,
                        'sha256':compute_file_sha256(rejected)},ensure_ascii=False).encode())
                    rejected_path = str(rejected)
                logger.warning(
                    "Download %s attempt %d failed: %s", url, attempt + 1, exc
                )
                if attempt + 1 < self.retries:
                    time.sleep(self.backoff_factor ** (attempt + 1) + random.random())
            finally:
                if temporary:
                    temporary.unlink(missing_ok=True)
        result = DownloadResult(url, destination, False, status, error_message=error)
        if content_validation:result.content_validation=content_validation
        if rejected_path:result.rejected_path=rejected_path
        return result


class BaseParser(abc.ABC):
    @abc.abstractmethod
    def parse(self, file_path, **kwargs):
        raise NotImplementedError
