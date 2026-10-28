"""File and checksum utilities with atomic write guarantees."""

import hashlib
import shutil
from datetime import datetime, timezone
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


def compute_text_sha256(file_path: Path) -> str:
    """SHA-256 of a text file with LF line endings (v15.5): a Windows checkout (CRLF, core.autocrlf) and a Unix one give the same hash,
    as the code identity does (marketdata.utils.code_identity)."""
    return hashlib.sha256(Path(file_path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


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

def _partial_paths(out: Path) -> tuple[Path, Path]:
    out = Path(out)
    return out.with_name(out.name + ".partial"), out.with_name(out.name + ".partial.marketdata")


def begin_output(out: Path) -> Path:
    """Folder where a product is written before being published at ``out`` (publish_output): one rerun rule for every command.

    - ``out`` already published (with manifest.json): handled by the caller before this call (verify or refuse);
    - ``out`` existing without manifest.json: refused, it is an unfinished or foreign folder (remove it or choose another);
    - ``out.partial`` left by an interrupted run of marketdata (with its owner mark): removed and the run starts again;
    - ``out.partial`` without the mark: refused, it was not created here.
    Junctions and links inside a leftover partial folder are never followed (the removal refuses them)."""
    out = Path(out)
    partial, mark = _partial_paths(out)
    if out.exists():
        raise ValueError(f"A pasta de saída já existe sem manifest.json (execução incompleta ou alheia): {out}; apague-a ou escolha outra")
    if partial.exists():
        if not mark.is_file():
            raise ValueError(f"{partial} existe e não foi criada por uma execução do marketdata; apague-a ou escolha outra saída")
        for folder, dirs, _ in os.walk(partial):
            if any(os.path.isjunction(os.path.join(folder, d)) or os.path.islink(os.path.join(folder, d)) for d in dirs):
                raise ValueError(f"{partial} contém junção ou link; não removo automaticamente")
        shutil.rmtree(partial)
    partial.mkdir(parents=True)
    mark.write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")
    return partial


def publish_output(partial: Path, out: Path, attempts: int = 10) -> None:
    """Rename the finished partial folder to its final name (retrying OneDrive locks) and drop the owner mark."""
    partial, out = Path(partial), Path(out)
    for attempt in range(attempts):
        try:
            os.replace(partial, out)
            break
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(min(0.1 * 2**attempt, 15))
    _partial_paths(out)[1].unlink(missing_ok=True)
