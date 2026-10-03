"""File and checksum utilities with atomic write guarantees."""

import hashlib
import os
import time
from pathlib import Path
import tempfile
import zipfile
from typing import Optional


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 hash of a file efficiently in chunks."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def verify_zip_file(file_path: Path) -> bool:
    """Check if file exists, is non-empty, and is a valid uncorrupted ZIP file."""
    if not file_path.exists() or file_path.stat().st_size == 0:
        return False
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            if not any(
                not item.is_dir() and item.file_size > 0 for item in zf.infolist()
            ):
                return False
            bad_file = zf.testzip()
            return bad_file is None
    except (zipfile.BadZipFile, OSError):
        return False


def replace_file(source: Path, destination: Path, attempts: int = 10):
    """Retry transient Windows sharing locks while preserving the old destination.

    Locks from sync clients (OneDrive) or scanners can last seconds: waits double from
    0.1 s, up to about 50 s in total over ``attempts`` tries."""
    for attempt in range(attempts):
        try:
            Path(source).replace(destination)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(min(0.1 * 2**attempt, 15))


def atomic_write_bytes(target_path: Path, data: bytes) -> None:
    """Write bytes to temporary file and atomically rename to target_path."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target_path.parent, delete=False) as f:
            temporary = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        replace_file(temporary, target_path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def atomic_write_parquet(target_path, frame):
    """Publish a complete Parquet without exposing partial bytes to readers."""
    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=target_path.parent, suffix=".parquet", delete=False
    ) as f:
        temporary = Path(f.name)
    try:
        frame.write_parquet(temporary, compression="zstd", row_group_size=100_000)
        replace_file(temporary, target_path)
    finally:
        temporary.unlink(missing_ok=True)
