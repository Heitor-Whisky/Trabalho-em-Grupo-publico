"""Code identity of a run: the sha256 of every marketdata module a command actually imports (its import closure).

Replaces three older rules that disagreed:
- a glob of marketdata/services and marketdata/analytics relative to the working directory (nothing hashed when run elsewhere;
  any edit to an unrelated service invalidated checkpoints; edits to sources/ and utils/ did not count);
- the sha256 of the module file alone (imported helpers ignored);
- a hand-picked list of files.

The closure is found statically (ast): ``import marketdata.x``, ``from marketdata.x import y`` (y may be a submodule) and relative
imports, also inside functions, resolved against the package folder found from this file, so the result does not depend on the
working directory. Keys are package-relative POSIX paths (``marketdata/services/x.py``).
"""
from __future__ import annotations

import ast
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Iterable

PACKAGE_ROOT = Path(__file__).resolve().parents[1]  # .../marketdata
PACKAGE = PACKAGE_ROOT.name


def _module_file(name: str) -> Path | None:
    if name != PACKAGE and not name.startswith(PACKAGE + "."):
        return None
    parts = name.split(".")[1:]
    base = PACKAGE_ROOT.joinpath(*parts) if parts else PACKAGE_ROOT
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    return None


def _module_name(path: Path) -> str:
    rel = path.relative_to(PACKAGE_ROOT).with_suffix("")
    parts = [p for p in rel.parts if p != "__init__"]
    return ".".join([PACKAGE, *parts])


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    current = _module_name(path).split(".")
    package = current if path.name == "__init__.py" else current[:-1]
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)] if node.level > 1 else package
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            found.add(module)
            found.update(f"{module}.{alias.name}" for alias in node.names)  # "from pkg import submodule"
    return found


@lru_cache(maxsize=None)
def import_closure(*modules: str) -> tuple[Path, ...]:
    """Files of the given marketdata modules and of every marketdata module they import, transitively (sorted)."""
    pending = [m for m in modules]
    seen: set[Path] = set()
    while pending:
        name = pending.pop()
        candidates = [name]
        parts = name.split(".")
        candidates += [".".join(parts[:i]) for i in range(len(parts) - 1, 0, -1)]  # parent packages run their __init__
        for candidate in candidates:
            path = _module_file(candidate)
            if path is None or path in seen:
                continue
            seen.add(path)
            pending.extend(_imports(path))
    if not any(_module_file(m) for m in modules):
        raise ValueError(f"módulo fora do pacote {PACKAGE}: {modules}")
    return tuple(sorted(seen))


def _sha256(path: Path) -> str:
    """sha256 of the source with LF line endings, so a Windows checkout (CRLF) and a Unix one give the same identity."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_identity(*modules: str) -> dict[str, str]:
    """{package-relative path: sha256} for the import closure of the modules."""
    return {path.relative_to(PACKAGE_ROOT.parent).as_posix(): _sha256(path) for path in import_closure(*modules)}


def code_signature(*modules: str) -> str:
    """One sha256 over the sorted identity: changes when, and only when, a module in the closure changes."""
    identity = code_identity(*modules)
    return hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(identity.items())).encode()).hexdigest()


def without_run_settings(config: dict, keys: Iterable[str] = ("workers", "memory_budget_gb", "memory_factor", "memory_weights")) -> dict:
    """Configuration without the execution settings that do not change results (top level and the 'integration' block)."""
    drop = set(keys)
    clean = {k: v for k, v in config.items() if k not in drop}
    if isinstance(clean.get("integration"), dict):
        clean["integration"] = {k: v for k, v in clean["integration"].items() if k not in drop}
    return clean
