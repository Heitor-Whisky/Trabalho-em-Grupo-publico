"""File and checksum utilities with atomic write guarantees."""

import hashlib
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
            bad_file = zf.testzip()
            return bad_file is None
    except (zipfile.BadZipFile, OSError):
        return False


def atomic_write_bytes(target_path: Path, data: bytes) -> None:
    """Write bytes to temporary file and atomically rename to target_path."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target_path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp_name = tmp.name

    tmp_path = Path(tmp_name)
    tmp_path.replace(target_path)
