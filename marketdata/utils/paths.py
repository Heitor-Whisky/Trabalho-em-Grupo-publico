"""Paths as manifests record them: relative to the project root when the file is inside it, so that a manifest names the same file on any
machine and in any folder of the project; absolute, with forward slashes, when the file is outside (staging in C:/motor_execucoes)."""
import os
from pathlib import Path


def project_root() -> Path:
    return Path(os.environ.get("MARKETDATA_ROOT") or Path(__file__).resolve().parents[2]).resolve()


def portable(path, root=None) -> str:
    """``path`` relative to ``root`` (the project root by default) when inside it; otherwise absolute. Always forward slashes."""
    p = Path(path).resolve()
    try:
        return p.relative_to(Path(root).resolve() if root is not None else project_root()).as_posix()
    except ValueError:
        return p.as_posix()
