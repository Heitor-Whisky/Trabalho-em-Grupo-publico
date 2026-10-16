"""Staging of heavy runs outside OneDrive: verified copy back to the project and safe removal of the staging folder.

The rule of the research runs (data/maintenance/staging_*): run in a staging root (default C:/motor_execucoes; MARKETDATA_STAGING_ROOT
overrides it), copy the final outputs to the project, check the copy by sha256, and only then remove the staging folder, with a record.
Before this module, every version had its own conferir_copia.py and remover_staging.py; they all followed the same steps:

- ``copy_verified(src, dst, select)``: copies the selected files (files already in the destination with the same size and sha256 are
  not rewritten; OneDrive locks are retried), then compares every file by sha256 on both sides and returns the record
  (origem, destino, arquivos, bytes, faltando, sobrando, sha256_diferente, identica, arquivos_conferidos);
- ``remove_staging(folder, record)``: removes a staging folder only when the copy record says the copy is identical, only inside the
  staging root, without following junctions or links (it refuses them), and returns the list of removed files with their sizes.
The default selection of a regeneration run is ``regeneration_selection`` (the cut used from v10f to v11.2).
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Callable, Iterable, Optional

from marketdata.utils.files import compute_file_sha256

TOP_FILES = {"analytical_wide.parquet", "basic_config.json", "legacy_config.json", "current_config.json", "execution_identity.json",
             "integration_recipe_changes.parquet", "regeneration_manifest.json"}


def staging_root() -> Path:
    return Path(os.environ.get("MARKETDATA_STAGING_ROOT", "C:/motor_execucoes"))


def regeneration_selection(root: Path, runs: Iterable[str] = ("pit", "restated")) -> list[str]:
    """Final outputs of a regeneration run: gaps, integration partitions and top files of each run, the reintegrated panel, the whole
    ICPC 09 regeneration and the memory log. Per-stage outputs (basic, legacy, current) and the intermediate long panel stay out, except
    each stage's regeneration_checkpoints.json (time and memory peak per company: the weights of the next run's memory scheduling)."""
    root = Path(root)
    files = []
    for run in runs:
        for folder in ("lacunas", "lacunas_final", "reintegrado", "regeneracao/integration_partitions"):
            if (root / run / folder).exists():
                files += [p for p in (root / run / folder).rglob("*") if p.is_file()]
        files += [root / run / "regeneracao" / n for n in TOP_FILES if (root / run / "regeneracao" / n).exists()]
        if (root / run / "regeneracao").exists():
            files += sorted((root / run / "regeneracao").glob("*/regeneration_checkpoints.json"))
    if (root / "icpc09/regeneracao").exists():
        files += [p for p in (root / "icpc09/regeneracao").rglob("*") if p.is_file()]
    if (root / "memoria.log").exists():
        files.append(root / "memoria.log")
    return sorted(p.relative_to(root).as_posix() for p in files)


def all_files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file())


def copy_verified(src: Path, dst: Path, select: Callable[[Path], list[str]] = all_files, attempts: int = 5) -> dict:
    src, dst = Path(src), Path(dst)
    files = select(src)
    copied = 0
    for rel in files:
        a, b = src / rel, dst / rel
        if b.exists() and b.stat().st_size == a.stat().st_size and compute_file_sha256(a) == compute_file_sha256(b):
            continue
        b.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(attempts):
            try:
                shutil.copy2(a, b)
                break
            except PermissionError:  # OneDrive may hold a fresh file for a moment
                if attempt == attempts - 1:
                    raise
                time.sleep(2 * (attempt + 1))
        copied += 1
    copies = select(dst)
    missing, extra = sorted(set(files) - set(copies)), sorted(set(copies) - set(files))
    rows, bad, total = [], [], 0
    for rel in files:
        if rel in missing:
            continue
        a, b = compute_file_sha256(src / rel), compute_file_sha256(dst / rel)
        size = (dst / rel).stat().st_size
        total += size
        rows.append({"arquivo": rel, "bytes": size, "sha256": b})
        if a != b:
            bad.append(rel)
    return {"origem": str(src), "destino": str(dst), "arquivos": len(files), "copiados": copied, "bytes": total, "faltando": missing,
            "sobrando": extra, "sha256_diferente": bad, "identica": not (missing or extra or bad), "arquivos_conferidos": rows}


def remove_staging(folder: Path, record: dict, root: Optional[Path] = None) -> list[dict]:
    """Remove the staging folder after an identical verified copy; refuses links, junctions and paths outside the staging root."""
    folder = Path(folder)
    root = Path(root or staging_root())
    if not record.get("identica"):
        raise ValueError("a cópia não foi conferida como idêntica; não removo o staging")
    if Path(record.get("origem", "")).resolve() != folder.resolve():
        raise ValueError("o registro da cópia é de outra pasta")
    absolute = os.path.normcase(os.path.abspath(folder))
    if not absolute.startswith(os.path.normcase(os.path.abspath(root)) + os.sep):
        raise ValueError(f"{folder} não está dentro do staging {root}")
    removed = []
    for current, dirs, names in os.walk(folder):
        for name in dirs:
            full = os.path.join(current, name)
            if os.path.isjunction(full) or os.path.islink(full):
                raise ValueError(f"junção ou link em {full}: não removo")
        for name in names:
            full = os.path.join(current, name)
            if os.path.islink(full):
                raise ValueError(f"link em {full}: não removo")
            removed.append({"arquivo": full, "bytes": os.path.getsize(full)})
    shutil.rmtree(folder)
    return removed
