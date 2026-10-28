"""Keyed comparison of estimation outputs (v16, phase 3): the lock of the module against the v15.5 scripts and, in phase 5, the comparison
of a new delivery with the previous one under an explicit list of admitted differences.

Tables are joined on their keys (unique on both sides), never by row order. Numbers are equal when both are NaN, when they are equal
(infinities included) or within the relative tolerance; other columns compare as values with NaN equal to NaN. Rows or columns present on
one side only are differences unless admitted: ``new_rows`` (a dict of column -> value that every admitted new row matches) and
``new_columns``.
"""
import math

import numpy as np
import pandas as pd


def _numeric(s):
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def cells_equal(a, b, rel_tol=1e-9, abs_tol=0.0):
    """Boolean array: the cells of two aligned columns that are equal under the rules above."""
    if _numeric(a) and _numeric(b):
        x, y = a.to_numpy(float), b.to_numpy(float)
        with np.errstate(invalid="ignore"):
            close = np.isclose(x, y, rtol=rel_tol, atol=abs_tol)
        return (x == y) | (np.isnan(x) & np.isnan(y)) | close
    x, y = a.astype(object), b.astype(object)
    both_missing = x.isna().to_numpy() & y.isna().to_numpy()
    return both_missing | (x.to_numpy() == y.to_numpy())


def compare_tables(new, old, keys, rel_tol=1e-9, abs_tol=0.0, new_rows=None, new_columns=()):
    """Differences between two tables keyed by ``keys``; returns a dict with ``ok``."""
    for side, f in (("nova", new), ("anterior", old)):
        if f.duplicated(keys).any():
            raise ValueError(f"chaves repetidas na tabela {side}: {keys}")
    only_new_cols = [c for c in new.columns if c not in old.columns]
    only_old_cols = [c for c in old.columns if c not in new.columns]
    j = new.merge(old, on=keys, how="outer", suffixes=("", "__old"), indicator=True)
    only_new, only_old = j[j["_merge"] == "left_only"], j[j["_merge"] == "right_only"]
    admitted = pd.Series(new_rows is not None and bool(new_rows), index=only_new.index)  # without new_rows no extra row is admitted
    for column, value in (new_rows or {}).items():
        admitted &= only_new[column] == value
    both = j[j["_merge"] == "both"]
    cells, largest = {}, {}
    for c in new.columns:
        if c in keys or c in only_new_cols:
            continue
        same = cells_equal(both[c], both[c + "__old"], rel_tol, abs_tol)
        if (~same).any():
            cells[c] = int((~same).sum())
        if _numeric(both[c]) and _numeric(both[c + "__old"]) and len(both):
            x, y = both[c].to_numpy(float), both[c + "__old"].to_numpy(float)
            with np.errstate(invalid="ignore", divide="ignore"):
                rel = np.abs(x - y) / np.maximum(np.abs(x), np.abs(y))
            rel = rel[np.isfinite(rel)]
            largest[c] = float(rel.max()) if len(rel) else 0.0
    bad_new_cols = [c for c in only_new_cols if c not in new_columns]
    result = {"linhas_nova": len(new), "linhas_anterior": len(old), "linhas_comuns": len(both), "so_na_nova": len(only_new),
              "so_na_nova_admitidas": int(admitted.sum()), "so_na_anterior": len(only_old), "colunas_so_na_nova": only_new_cols,
              "colunas_so_na_anterior": only_old_cols, "celulas_diferentes": cells,
              "maior_diferenca_relativa": max(largest.values(), default=0.0)}
    result["ok"] = not cells and not len(only_old) and bool(admitted.all()) and not bad_new_cols and not only_old_cols
    return result


def compare_json(new, old, rel_tol=1e-9, ignore=(), new_keys=(), path=""):
    """Differences between two JSON values (floats within the relative tolerance); keys in ``ignore`` are skipped at any depth and
    top-level keys in ``new_keys`` may exist only in ``new``."""
    if isinstance(new, dict) and isinstance(old, dict):
        out = []
        for k in sorted(set(new) | set(old)):
            if k in ignore:
                continue
            if k not in old:
                if not (path == "" and k in new_keys):
                    out.append(f"{path}.{k}: só na nova")
            elif k not in new:
                out.append(f"{path}.{k}: só na anterior")
            else:
                out += compare_json(new[k], old[k], rel_tol, ignore, new_keys, f"{path}.{k}")
        return out
    if isinstance(new, list) and isinstance(old, list):
        if len(new) != len(old):
            return [f"{path}: {len(new)} contra {len(old)} itens"]
        return [d for i, (x, y) in enumerate(zip(new, old)) for d in compare_json(x, y, rel_tol, ignore, new_keys, f"{path}[{i}]")]
    if isinstance(new, (int, float)) and isinstance(old, (int, float)) and not isinstance(new, bool) and not isinstance(old, bool):
        if new == old or (isinstance(new, float) and isinstance(old, float) and math.isnan(new) and math.isnan(old)):
            return []
        return [] if math.isclose(new, old, rel_tol=rel_tol, abs_tol=0.0) else [f"{path}: {new} | {old}"]
    return [] if new == old else [f"{path}: {str(new)[:80]} | {str(old)[:80]}"]
