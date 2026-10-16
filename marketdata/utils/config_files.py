"""Research configuration files with inheritance: ``"extends": "<base.json>"`` plus the keys that change.

Instead of copying a 1,500-line configuration to change three keys (gerar_config_vN.py), a version can say only what differs:

    {"extends": "prepare_didactic_panel_v11_3.json", "output": "...", "dictionary_fixes": true}

Rules, applied recursively from the base to the derived file:
- objects are merged key by key; a key set to null in the derived file is removed;
- lists and scalars replace the base value (a list is never merged item by item);
- ``extends`` may chain (a base may extend another); cycles are refused;
- paths of the base keep their meaning: ``inputs`` values and ``output`` written in a base are made absolute against the folder of
  the file that wrote them, so a derived file in another folder still points to the same files.
The resolved configuration is what the commands hash in their signatures and save as the effective configuration.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PATH_KEYS = ("output",)
PATH_GROUPS = ("inputs",)


def _absolute(value: Any, folder: Path) -> Any:
    if isinstance(value, str) and value and not Path(value).is_absolute():
        return str((folder / value).resolve())
    if isinstance(value, list):
        return [_absolute(v, folder) for v in value]
    return value


def _anchor(cfg: dict, folder: Path) -> dict:
    """Paths of a base configuration made absolute against its own folder."""
    out = dict(cfg)
    for key in PATH_KEYS:
        if key in out:
            out[key] = _absolute(out[key], folder)
    for group in PATH_GROUPS:
        if isinstance(out.get(group), dict):
            out[group] = {k: _absolute(v, folder) for k, v in out[group].items()}
    return out


def merge(base: Any, patch: Any) -> Any:
    if isinstance(base, dict) and isinstance(patch, dict):
        out = dict(base)
        for key, value in patch.items():
            if value is None:
                out.pop(key, None)
            else:
                out[key] = merge(base.get(key), value) if key in base else value
        return out
    return patch


def load_config_file(path: Path, _seen: tuple = ()) -> dict:
    """Configuration with its ``extends`` chain resolved (the derived file's own relative paths stay relative to it)."""
    path = Path(path).resolve()
    if path in _seen:
        raise ValueError(f"extends em ciclo: {' -> '.join(str(p) for p in (*_seen, path))}")
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    parent = cfg.pop("extends", None)
    if parent is None:
        return cfg
    base_path = (path.parent / parent).resolve()
    base = _anchor(load_config_file(base_path, (*_seen, path)), base_path.parent)
    resolved = merge(base, cfg)
    resolved["extends_resolved"] = [str(base_path)] + base.get("extends_resolved", [])
    return resolved
