"""Master lock of the research deliveries: compares two deliveries cell by cell, and every difference needs a cause read outside them.

    python -m marketdata.validation.delivery_lock <config.json>

``run`` compares and writes the outputs; ``require`` also raises when a cell has no cause. A broken guard (missing file, repeated key,
invalid configuration, output that could not be written) raises ``LockError`` and nothing is decided: there is no partial result. Exit
code: 0 only with ``tudo_ok``. There is no inherited chain, every lock is one configuration of this module.

Each check returns a situation: ``ok``, ``falha`` or ``dispensada`` (section declared null in the configuration).
- esquema: names, types and order of the columns; new, removed and retyped columns against the declared lists;
- linhas: rows only in A or only in B, each with a cause declared by the full key (never by company);
- celulas: every changed cell (numeric tolerance, NaN and infinite values never tolerated) with a cause by cell. ``column_map`` maps each
  column of the table to its source variables; a cause admits (source key, source variable) and the cell passes if one of its sources
  is admitted. value -> value above the cause's magnitude limit fails, unless in the cause's nominal exceptions; NA -> value and
  value -> NA are counted apart;
- recalculo_winsor: every ``<variable><suffix>`` of B, changed or not, equals clip(variable, lower, upper) with the bounds of B, NA where
  ``<variable>_admissible`` is not true. A winsorized cell never passes by cause;
- recalculo_historico: the company history columns of B, changed or not, equal their count. A history cell never passes by cause;
- limites: the bounds tables of A and B. A changed bound needs a cause by (variable, date): a cell of the variable or of its admissibility
  with cause on that date, a key of a new or retired row on that date, or a source cell of the variable on that date (the population
  has rows outside the base). The bounds are compared, not recalculated: the population is not in the base;
- dicionario: variables altered, new and removed exactly as declared;
- cenarios: counts within the tolerance (or nominal exception), new and removed scenarios exactly as declared.

Configuration (JSON; relative paths from the configuration's folder; every key below is required except ``tolerance`` and ``null_test``,
and a section that does not apply is written null):
    labels: {a, b}                the real version labels, different from each other; they name the outputs
    a, b, output                  folders; the output folder cannot be inside a delivery. a == b only with null_test: true and no causes
    table: {file, key}            the compared table and its key
    tolerance: {relative, absolute}
    declared_columns: {added: [], removed: [], type_changes: {column: [type in A, type in B]}}
    column_map: {column: [source variables]}   a column outside the map has no cause
    causes: [{name, source, max_relative_change, max_absolute_change (optional), exceptions: [{key: {...}, column, reason}]}]
    row_causes: [{name, direction: nova | retirada, source: {path, where (optional)}}]
    winsorization: {suffixes: {suffix: bounds file}, date_column, source_date_column, max_relative_change, max_absolute_change (optional),
                    exceptions: [{variable, signal_date, reason}]}
    history: {group, columns: {column: rule}}  rule: {count: rows, where (optional boolean column)} or {count: prior_dates, table, date,
                    where, predecessors: [{company_id, predecessor}]}: earlier distinct dates of the company in a table of B
    dictionary: {file, altered: [], added: [], removed: []}
    scenarios: {file, key, tolerance: {count column: max absolute change}, added: [], removed: [], exceptions: {scenario: reason}}

Sources of a cause, always outside the two deliveries; ``key`` has at least two columns of the table, and ``where`` ({column: value or
list}, not for diff) filters the rows:
    {kind: list, path, key, columns_field, separator}   a row per key, the changed columns in one field (linhas_alteradas_formacao_*.csv)
    {kind: long, path, key, column_field}               a row per cell (diferencas_*.csv, corrections with a variable column)
    {kind: keys, path, key, columns: []}                a row per key, the columns in the configuration (capitalization)
    {kind: diff, a, b, key, column_field (optional)}    the cells that differ between two files outside the deliveries (lineage metadata)

Outputs in the output folder, all with the execution id: trava_mestra.json, trava_mestra_celulas.csv, trava_mestra_linhas.csv and
trava_mestra_limites.csv. They are deleted at the start, written in this execution and read back; a previous result is never read.
Tables are handled as polars frames; a date key (name ending in ``_date``) is compared by its first 10 characters.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.utils.files import compute_file_sha256

OK, FAIL, WAIVED = "ok", "falha", "dispensada"
DEFAULT_TOLERANCE = {"relative": 1e-12, "absolute": 1e-14}  # the one of trava_formacao_v16.py
WITH_CAUSE, NO_CAUSE, ABOVE_LIMIT = "com_causa", "sem_causa", "acima_do_limite"
RECALCULATED, DIVERGENT = "recalculado", "recalculo_divergente"
COMMON, WINSOR, HISTORY = "comum", "winsor", "historico"
OUTPUTS = {"json": "trava_mestra.json", "celulas": "trava_mestra_celulas.csv", "linhas": "trava_mestra_linhas.csv",
           "limites": "trava_mestra_limites.csv"}
REQUIRED = {"labels", "a", "b", "output", "table", "declared_columns", "column_map", "causes", "row_causes", "winsorization", "history",
            "dictionary", "scenarios"}
OPTIONAL = {"tolerance", "null_test"}
LIMIT_KEY = ["variable", "signal_date", "scope", "population"]
LIMIT_MAGNITUDE = ("lower", "upper")  # the other columns of a bounds table are counts, which follow the rows
EMPTY_CELLS = {"coluna": pl.String, "mudanca": pl.String, "valor_a": pl.String, "valor_b": pl.String, "variacao_relativa": pl.Float64,
               "variacao_absoluta": pl.Float64}


class LockError(RuntimeError):
    """A guard of the lock: the comparison cannot be trusted, so it stops."""


def _check(code: str, situation: str, description: str, **details) -> dict:
    return {"checagem": code, "situacao": situation, "descricao": description, **details}


def _situation(ok: bool) -> str:
    return OK if ok else FAIL


def _read(path: Path) -> pl.DataFrame:
    if not path.is_file():
        raise LockError(f"arquivo ausente: {path}")
    return pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)


def _key_expr(name: str, alias: Optional[str] = None) -> pl.Expr:
    """A key as text; a date key by its day (Datetime in the base, text in the audit tables)."""
    expr = pl.col(name).cast(pl.String)
    return (expr.str.slice(0, 10) if name.endswith("_date") or (alias or "").endswith("_date") else expr).alias(alias or name)


def _keyed(df: pl.DataFrame, key: list, where: str) -> pl.DataFrame:
    missing = [c for c in key if c not in df.columns]
    if missing:
        raise LockError(f"{where}: colunas de chave ausentes: {missing}")
    df = df.with_columns([_key_expr(c) for c in key])
    if df.select(pl.any_horizontal(pl.col(key).is_null()).any()).item():
        raise LockError(f"{where}: chave nula")
    if df.select(key).is_duplicated().any():
        raise LockError(f"{where}: chave repetida")
    return df


def _text(expr: pl.Expr, dtype) -> pl.Expr:
    if isinstance(dtype, pl.List):
        return expr.list.eval(pl.element().cast(pl.String)).list.join("|")
    return expr.cast(pl.String)


def _is_na(expr: pl.Expr, dtype) -> pl.Expr:
    return expr.is_null() | expr.is_nan().fill_null(False) if dtype.is_float() else expr.is_null()


def _differs(a: pl.Expr, b: pl.Expr, type_a, type_b, tolerance: dict) -> pl.Expr:
    """Cell mask: true where the cells differ. Same formula of the older locks for finite numbers, but in polars a comparison with NaN is
    true and inf <= inf too, so that formula alone took NaN -> 1 and inf -> 1 as equal: only two finite numbers get the tolerance."""
    if type_a.is_numeric() and type_b.is_numeric() and (type_a.is_float() or type_b.is_float()):
        x, y = a.cast(pl.Float64), b.cast(pl.Float64)
        finite = (x.is_finite() & y.is_finite()).fill_null(False)
        close = ((x - y).abs() <= tolerance["relative"] * (x.abs() + y.abs()) + tolerance["absolute"]).fill_null(False)
        return ~((x.is_null() & y.is_null()) | (x.is_nan() & y.is_nan()).fill_null(False) | (x == y).fill_null(False) | (finite & close))
    if type_a == type_b:
        return a.ne_missing(b)
    return _text(a, type_a).ne_missing(_text(b, type_b))


def _change_columns(a: pl.Expr, b: pl.Expr, type_a, type_b) -> list:
    """mudanca, valor_a, valor_b and the relative and absolute variation (numbers only) of a changed cell, for the magnitude limits."""
    na_a, na_b = _is_na(a, type_a), _is_na(b, type_b)
    change = (pl.when(na_a & na_b).then(pl.lit("na_na")).when(na_a).then(pl.lit("na_valor")).when(na_b).then(pl.lit("valor_na"))
              .otherwise(pl.lit("valor_valor")).alias("mudanca"))
    if type_a.is_numeric() and type_b.is_numeric():
        x, y = a.cast(pl.Float64), b.cast(pl.Float64)
        absolute = (y - x).abs()
        relative = absolute / pl.max_horizontal(x.abs(), y.abs())
    else:
        absolute = relative = pl.lit(None, dtype=pl.Float64)
    return [change, _text(a, type_a).alias("valor_a"), _text(b, type_b).alias("valor_b"), relative.alias("variacao_relativa"),
            absolute.alias("variacao_absoluta")]


def _within(max_relative, max_absolute) -> pl.Expr:
    """A value -> value number within one of the limits; NA changes and non-numeric cells have no magnitude."""
    relative, absolute = pl.col("variacao_relativa"), pl.col("variacao_absoluta")
    inside = (relative <= max_relative).fill_null(False)
    if max_absolute is not None:
        inside = inside | (absolute <= max_absolute).fill_null(False)
    return (pl.col("mudanca") != "valor_valor") | relative.is_null() | inside


def _where(df: pl.DataFrame, where: Optional[dict], name: str) -> pl.DataFrame:
    for column, values in (where or {}).items():
        if column not in df.columns:
            raise LockError(f"{name}: coluna do filtro ausente: {column}")
        df = df.filter(pl.col(column).cast(pl.String).is_in(values if isinstance(values, list) else [values]))
    return df


def _outside(path: Path, deliveries: tuple, name: str) -> Path:
    """A cause read from a compared delivery would confirm itself."""
    if any(path.is_relative_to(d) for d in deliveries):
        raise LockError(f"{name}: a causa tem de vir de fora das entregas: {path}")
    return path


def _source_cells(name: str, source: dict, resolve, deliveries: tuple, tolerance: dict) -> tuple:
    """The admitted cells of a source: key columns plus ``@origem``; and the files read, with their sha256."""
    kind, key = source.get("kind"), source.get("key") or []
    if len(key) < 2:
        raise LockError(f"{name}: a chave da causa tem de ir além da companhia: {key}")
    if kind == "diff":
        pa, pb = (_outside(resolve(source[s]), deliveries, name) for s in ("a", "b"))
        cells = _diff_cells(name, _read(pa), _read(pb), key, source.get("column_field"), tolerance)
        files = [pa, pb]
    elif kind in ("list", "long", "keys"):
        path = _outside(resolve(source["path"]), deliveries, name)
        df = _where(_read(path), source.get("where"), name)
        missing = [c for c in key if c not in df.columns]
        if missing:
            raise LockError(f"{name}: colunas de chave ausentes em {path.name}: {missing}")
        df = df.with_columns([_key_expr(c) for c in key])
        if kind == "list":
            field = source["columns_field"]
            cells = df.select(*key, pl.col(field).str.split(source.get("separator", ", ")).alias("@origem")).explode("@origem")
        elif kind == "long":
            cells = df.select(*key, pl.col(source["column_field"]).alias("@origem"))
        else:
            cells = df.select(key).join(pl.DataFrame({"@origem": source["columns"]}, schema={"@origem": pl.String}), how="cross")
        files = [path]
    else:
        raise LockError(f"{name}: tipo de fonte desconhecido: {kind}")
    return cells.unique(), {p.name: compute_file_sha256(p) for p in files}


def _diff_cells(name: str, a: pl.DataFrame, b: pl.DataFrame, key: list, field: Optional[str], tolerance: dict) -> pl.DataFrame:
    """Cells that differ between two files: with ``field``, the variable of the row names the cell; without, the differing column."""
    whole = key + ([field] if field else [])
    a, b = _keyed(a, whole, f"{name} (a)"), _keyed(b, whole, f"{name} (b)")
    columns = [c for c in a.columns if c in b.columns and c not in whole]
    j = (a.with_columns(pl.lit(True).alias("@em_a")).rename({c: c + "@a" for c in columns})
         .join(b.with_columns(pl.lit(True).alias("@em_b")).rename({c: c + "@b" for c in columns}), on=whole, how="full", coalesce=True))
    only_one = pl.col("@em_a").is_null() | pl.col("@em_b").is_null()
    masks = {c: only_one | _differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], tolerance) for c in columns}
    if field:
        return j.filter(pl.any_horizontal(list(masks.values()))).select(*key, pl.col(field).alias("@origem"))
    frames = [j.filter(m).select(*key, pl.lit(c).alias("@origem")) for c, m in masks.items()]
    return pl.concat(frames) if frames else pl.DataFrame(schema={**{c: pl.String for c in key}, "@origem": pl.String})


def _load_causes(cfg: dict, key: list, table_columns: set, resolve, deliveries: tuple, tolerance: dict) -> list:
    causes = []
    for c in cfg["causes"]:
        name = c.get("name")
        if not name or name in [x["name"] for x in causes]:
            raise LockError(f"causa sem nome ou repetida: {name}")
        if not isinstance(c.get("max_relative_change"), (int, float)):
            raise LockError(f"{name}: limite de magnitude obrigatório (max_relative_change)")
        cells, files = _source_cells(name, c.get("source") or {}, resolve, deliveries, tolerance)
        source_key = [k for k in cells.columns if k != "@origem"]
        outside_table = [k for k in source_key if k not in table_columns]
        if outside_table:
            raise LockError(f"{name}: chave da causa fora da tabela: {outside_table}")
        rows = []
        for e in c.get("exceptions") or []:
            if not e.get("reason") or sorted(e.get("key") or []) != sorted(key) or not e.get("column"):
                raise LockError(f"{name}: exceção precisa da chave inteira, da coluna e do motivo: {e}")
            rows.append({**e["key"], "coluna": e["column"]})
        exceptions = pl.DataFrame(rows, schema={**{k: pl.String for k in key}, "coluna": pl.String})
        causes.append({"name": name, "cells": cells, "key": source_key, "files": files, "exceptions": exceptions,
                       "max_relative": c["max_relative_change"], "max_absolute": c.get("max_absolute_change")})
    return causes


def _assign_causes(cells: pl.DataFrame, causes: list, origin: pl.DataFrame, key: list) -> pl.DataFrame:
    """causa and situacao of the ordinary cells: the first cause that admits the cell within its limit; a cell admitted only above a limit
    stays ``acima_do_limite`` with the name of that cause; otherwise ``sem_causa``."""
    remaining = cells.with_row_index("@id")
    done, above = [], []
    for c in causes:
        hit = (remaining.join(origin, on="coluna").join(c["cells"], on=c["key"] + ["@origem"], how="semi").unique("@id")
               .drop("@origem").join(c["exceptions"].with_columns(pl.lit(True).alias("@excecao")), on=key + ["coluna"], how="left"))
        inside = _within(c["max_relative"], c["max_absolute"]) | pl.col("@excecao").fill_null(False)
        name = pl.lit(c["name"]).alias("causa")
        done.append(hit.filter(inside).with_columns(name, pl.lit(WITH_CAUSE).alias("situacao")).drop("@excecao"))
        above.append(hit.filter(~inside).with_columns(name, pl.lit(ABOVE_LIMIT).alias("situacao")).drop("@excecao"))
        remaining = remaining.join(done[-1], on="@id", how="anti")
    over = pl.concat(above).join(remaining.select("@id"), on="@id", how="semi").unique("@id", keep="first") if above else None
    rest = remaining if over is None else remaining.join(over, on="@id", how="anti")
    rest = rest.with_columns(pl.lit(None, dtype=pl.String).alias("causa"), pl.lit(NO_CAUSE).alias("situacao"))
    frames = done + ([over] if over is not None else []) + [rest]
    return pl.concat(frames).drop("@id")


def _compare_schema(a: pl.DataFrame, b: pl.DataFrame, declared: dict) -> tuple:
    added = [c for c in b.columns if c not in a.columns]
    removed = [c for c in a.columns if c not in b.columns]
    order_a, order_b = [c for c in a.columns if c in b.columns], [c for c in b.columns if c in a.columns]
    types = {c: [str(a.schema[c]), str(b.schema[c])] for c in order_a if a.schema[c] != b.schema[c]}
    expected_types = {c: list(v) for c, v in (declared.get("type_changes") or {}).items()}
    ok = (sorted(added) == sorted(declared.get("added") or []) and sorted(removed) == sorted(declared.get("removed") or [])
          and order_a == order_b and types == expected_types)
    return _check("esquema", _situation(ok), "nomes, tipos e ordem das colunas contra as listas declaradas", colunas_novas=added,
                  colunas_retiradas=removed, ordem_igual=order_a == order_b, tipos_alterados=types, tipos_declarados=expected_types), order_a


def _compare_rows(a: pl.DataFrame, b: pl.DataFrame, cfg: dict, key: list, resolve, deliveries: tuple) -> tuple:
    """Rows only in one side, each needing a cause by the full key; a declared key without a row is only reported."""
    frames = {"nova": b.join(a, on=key, how="anti"), "retirada": a.join(b, on=key, how="anti")}
    declared = {"nova": [], "retirada": []}
    unused = 0
    for r in cfg["row_causes"]:
        name, direction = r.get("name"), r.get("direction")
        if not name or direction not in declared:
            raise LockError(f"causa de linha sem nome ou direção: {r}")
        source = r.get("source") or {}
        path = _outside(resolve(source["path"]), deliveries, name)
        keys = _where(_read(path), source.get("where"), name)
        missing = [c for c in key if c not in keys.columns]
        if missing:
            raise LockError(f"{name}: causa de linha exige a chave inteira, faltam {missing}")
        keys = keys.select([_key_expr(c) for c in key]).unique().with_columns(pl.lit(name).alias("causa"))
        unused += keys.join(frames[direction], on=key, how="anti").height
        declared[direction].append(keys)
    rows = []
    for direction, frame in frames.items():
        f = frame.select(key).with_columns(pl.lit(direction).alias("direcao"))
        if declared[direction]:
            f = f.join(pl.concat(declared[direction]).unique(key, keep="first"), on=key, how="left")
        else:
            f = f.with_columns(pl.lit(None, dtype=pl.String).alias("causa"))
        rows.append(f)
    rows = pl.concat(rows).with_columns(pl.when(pl.col("causa").is_null()).then(pl.lit(NO_CAUSE)).otherwise(pl.lit(WITH_CAUSE)).alias("situacao"))
    without = rows.filter(pl.col("situacao") == NO_CAUSE)
    check = _check("linhas", _situation(without.height == 0), "linhas novas e retiradas, cada uma com causa pela chave inteira",
                   novas=frames["nova"].height, retiradas=frames["retirada"].height, sem_causa=without.height,
                   exemplos_sem_causa=without.head(20).to_dicts(), chaves_declaradas_sem_linha=unused)
    return check, rows, frames


def _changed_cells(a: pl.DataFrame, b: pl.DataFrame, common: list, key: list, extras: list, tolerance: dict) -> pl.DataFrame:
    """Long frame of the changed cells of the rows in both sides; only the changed columns are expanded."""
    joined = (a.select(key + common).rename({c: c + "@a" for c in common})
              .join(b.select(key + sorted(set(common) | set(extras))).rename({c: c + "@b" for c in sorted(set(common) | set(extras))}), on=key))
    columns = {c: (pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c]) for c in common}
    counts = joined.select([_differs(*v, tolerance).sum().alias(c) for c, v in columns.items()]).row(0, named=True) if columns else {}
    frames = [joined.filter(_differs(*columns[c], tolerance)).select(*key, *[_key_expr(e + "@b", e) for e in extras], pl.lit(c).alias("coluna"),
                                                                     *_change_columns(*columns[c]))
              for c, n in counts.items() if n]
    if frames:
        return pl.concat(frames)
    return pl.DataFrame(schema={**{c: pl.String for c in key + extras}, **EMPTY_CELLS})


def _bounds(path: Path, where: str) -> pl.DataFrame:
    df = _read(path)
    missing = [c for c in LIMIT_KEY + list(LIMIT_MAGNITUDE) if c not in df.columns]
    if missing:
        raise LockError(f"{where}: colunas ausentes: {missing}")
    return _keyed(df, LIMIT_KEY, where)


def _divergent(w: pl.DataFrame, column: str, key: list, dtype, tolerance: dict) -> pl.DataFrame:
    """Rows where the column of B differs from ``@esperado``."""
    actual, expected = pl.col(column).cast(dtype), pl.col("@esperado")
    return w.filter(_differs(actual, expected, dtype, dtype, tolerance)).select(*key, pl.lit(column).alias("coluna"), actual.cast(pl.String).alias("valor_b"),
                                                                                expected.cast(pl.String).alias("esperado"))


def _concat_divergent(frames: list, key: list) -> pl.DataFrame:
    return pl.concat(frames) if frames else pl.DataFrame(schema={**{k: pl.String for k in key}, "coluna": pl.String, "valor_b": pl.String, "esperado": pl.String})


def _recalculate_winsor(b: pl.DataFrame, folder: Path, spec: dict, key: list, tolerance: dict) -> tuple:
    """Every winsorized column of B against clip(original, lower, upper) with the bounds of B, NA where not admissible. Returns the divergent
    cells, the winsorized columns, their source variable and the admissible values without a bound."""
    date = spec["date_column"]
    if date not in b.columns:
        raise LockError(f"coluna de data da winsorização ausente: {date}")
    work = b.with_columns(_key_expr(date, "@data"))
    frames, columns, without_bound = [], {}, {}
    for suffix, file in spec["suffixes"].items():
        bounds = _bounds(folder / file, file)
        if bounds.select(["variable", "signal_date"]).is_duplicated().any():
            raise LockError(f"{file}: mais de um limite por variável e data")
        for c in [c for c in b.columns if c.endswith(suffix)]:
            original = c[: -len(suffix)]
            if original not in b.columns:
                raise LockError(f"{c}: coluna original ausente: {original}")
            columns[c] = original
            limits = (bounds.filter(pl.col("variable") == original)
                      .select(pl.col("signal_date").alias("@data"), pl.col("lower").cast(pl.Float64).fill_nan(None).alias("@lower"),
                              pl.col("upper").cast(pl.Float64).fill_nan(None).alias("@upper")))
            if limits.is_empty():
                raise LockError(f"{file}: nenhum limite de {original}")
            x = pl.col(original).cast(pl.Float64).fill_nan(None)
            admissible = original + "_admissible"
            allowed = pl.col(admissible).fill_null(False) if admissible in b.columns else pl.lit(True)
            clipped = (pl.when((x < pl.col("@lower")).fill_null(False)).then(pl.col("@lower"))
                       .when((x > pl.col("@upper")).fill_null(False)).then(pl.col("@upper")).otherwise(x))
            no_bound = allowed & x.is_not_null() & (pl.col("@lower").is_null() | pl.col("@upper").is_null())
            w = work.join(limits, on="@data", how="left").with_columns(pl.when(allowed).then(clipped).otherwise(None).alias("@esperado"),
                                                                       no_bound.alias("@sem_limite"))
            n = int(w["@sem_limite"].sum())
            if n:
                without_bound[c] = n
            frames.append(_divergent(w, c, key, pl.Float64, tolerance))
    return _concat_divergent(frames, key), columns, without_bound


def _prior_dates(b: pl.DataFrame, folder: Path, group: str, rule: dict) -> pl.DataFrame:
    """Per row of B: earlier distinct dates of the company in a table of B (the rows that pass ``where``), counting the predecessor's."""
    date = rule["date"]
    b = b.with_columns(_key_expr(date))
    table = _read(folder / rule["table"])
    pool = table.filter(pl.col(rule["where"]).fill_null(False)).select(_key_expr(group), _key_expr(date)).unique()
    relabeled = [pool.filter(pl.col(group) == p["predecessor"]).with_columns(pl.lit(p["company_id"]).alias(group))
                 for p in rule.get("predecessors") or []]
    pool = pl.concat([pool, *relabeled]).unique()
    pool = pool.with_columns((pl.col(date).rank("dense").over(group) - 1).cast(pl.Int64).alias("@esperado"))
    return b.join(pool, on=[group, date], how="left")


def _recalculate_history(b: pl.DataFrame, folder: Path, spec: dict, key: list) -> tuple:
    """Every history column of B against its count; never accepted by cause."""
    group = spec["group"]
    frames, columns = [], list(spec["columns"])
    for c, rule in spec["columns"].items():
        if c not in b.columns:
            raise LockError(f"coluna de histórico ausente: {c}")
        count = rule.get("count")
        if count == "rows":
            flag = pl.col(rule["where"]).fill_null(False) if rule.get("where") else pl.col(group).is_not_null()
            w = b.with_columns(flag.cast(pl.Int64).sum().over(group).cast(pl.Int64).alias("@esperado"))
        elif count == "prior_dates":
            w = _prior_dates(b, folder, group, rule)
        else:
            raise LockError(f"{c}: regra de contagem desconhecida: {count}")
        frames.append(_divergent(w, c, key, pl.Int64, DEFAULT_TOLERANCE))
    return _concat_divergent(frames, key), columns


def _resolve_recalculated(cells: pl.DataFrame, divergent: pl.DataFrame, key: list, cause: str) -> pl.DataFrame:
    match = key + ["coluna"]
    wrong = cells.join(divergent, on=match, how="semi").with_columns(pl.lit(None, dtype=pl.String).alias("causa"), pl.lit(DIVERGENT).alias("situacao"))
    right = cells.join(divergent, on=match, how="anti").with_columns(pl.lit(cause).alias("causa"), pl.lit(RECALCULATED).alias("situacao"))
    return pl.concat([right, wrong])


def _limit_cells(file: str, a: Path, b: Path, tolerance: dict) -> pl.DataFrame:
    la, lb = _bounds(a / file, f"{file} (a)"), _bounds(b / file, f"{file} (b)")
    values = [c for c in la.columns if c in lb.columns and c not in LIMIT_KEY]
    j = la.rename({c: c + "@a" for c in values}).join(lb.rename({c: c + "@b" for c in values}), on=LIMIT_KEY)
    frames = []
    for c in values:
        x, y = pl.col(c + "@a"), pl.col(c + "@b")
        frames.append(j.filter(_differs(x, y, la.schema[c], lb.schema[c], tolerance))
                      .select(*LIMIT_KEY, pl.lit(c).alias("coluna"), *_change_columns(x, y, la.schema[c], lb.schema[c])))
    text, number = pl.lit(None, dtype=pl.String), pl.lit(None, dtype=pl.Float64)
    for frame, change in ((la.join(lb, on=LIMIT_KEY, how="anti"), "linha_retirada"), (lb.join(la, on=LIMIT_KEY, how="anti"), "linha_nova")):
        frames.append(frame.select(*LIMIT_KEY, pl.lit("(linha)").alias("coluna"), pl.lit(change).alias("mudanca"), text.alias("valor_a"), text.alias("valor_b"),
                                   number.alias("variacao_relativa"), number.alias("variacao_absoluta")))
    return pl.concat(frames).with_columns(pl.lit(file).alias("arquivo"))


def _compare_limits(spec: dict, a: Path, b: Path, tolerance: dict, cells: pl.DataFrame, originals: dict, frames: dict, causes: list,
                    column_map: dict) -> tuple:
    """A changed bound needs a cause on its (variable, date); the bound is not recalculated (its population is not in the base)."""
    date, source_date = spec["date_column"], spec["source_date_column"]
    variables = sorted(set(originals.values()))
    by_column = {c: v for v in variables for c in (v, v + "_admissible")}
    with_cause = pl.col("situacao") == WITH_CAUSE
    drivers = [cells.filter(with_cause & pl.col("coluna").is_in(list(by_column))).select(pl.col("coluna").replace_strict(by_column, default=None).alias("variable"),
                                                                                         pl.col(date).alias("signal_date"))]
    moved = [f.filter(with_cause).select(_key_expr(date, "signal_date")) for f in frames.values()]
    all_variables = pl.DataFrame({"variable": variables}, schema={"variable": pl.String})
    drivers.append(pl.concat(moved).unique().join(all_variables, how="cross").select("variable", "signal_date"))
    origin = pl.DataFrame([{"variable": v, "@origem": o} for v in variables for o in column_map.get(v, [])], schema={"variable": pl.String, "@origem": pl.String})
    for c in causes:
        if source_date in c["key"]:
            dated = c["cells"].select(pl.col(source_date).alias("signal_date"), "@origem").unique()
            drivers.append(dated.join(origin, on="@origem").select("variable", "signal_date"))
    admitted = pl.concat(drivers).unique().with_columns(pl.lit(True).alias("@causa"))
    rows = []
    for e in spec.get("exceptions") or []:
        if not e.get("reason") or not e.get("variable") or not e.get("signal_date"):
            raise LockError(f"exceção de limite precisa de variável, data e motivo: {e}")
        rows.append({"variable": e["variable"], "signal_date": e["signal_date"]})
    exceptions = pl.DataFrame(rows, schema={"variable": pl.String, "signal_date": pl.String}).with_columns(pl.lit(True).alias("@excecao"))
    limits = pl.concat([_limit_cells(file, a, b, tolerance) for file in spec["suffixes"].values()])
    limits = limits.join(admitted, on=["variable", "signal_date"], how="left").join(exceptions, on=["variable", "signal_date"], how="left")
    within = _within(spec["max_relative_change"], spec.get("max_absolute_change")) | ~pl.col("coluna").is_in(list(LIMIT_MAGNITUDE)) | pl.col("@excecao").fill_null(False)
    situation = pl.when(pl.col("@causa").is_null()).then(pl.lit(NO_CAUSE)).when(within).then(pl.lit(WITH_CAUSE)).otherwise(pl.lit(ABOVE_LIMIT))
    limits = limits.with_columns(situation.alias("situacao")).drop("@causa", "@excecao")
    bad = limits.filter(pl.col("situacao") != WITH_CAUSE)
    check = _check("limites", _situation(bad.height == 0), "limites alterados com causa por variável e data; os limites são comparados, não recalculados",
                   celulas_alteradas=limits.height, linhas_alteradas=limits.select("arquivo", "variable", "signal_date").unique().height,
                   por_situacao=_counts(limits, "situacao"), exemplos_sem_causa=bad.head(20).to_dicts())
    return check, limits


def _counts(df: pl.DataFrame, column: str) -> dict:
    return {str(k): int(n) for k, n in df.group_by(column).len().sort(column).iter_rows()}


def _compare_dictionary(spec: dict, a: Path, b: Path) -> dict:
    da, db = _keyed(_read(a / spec["file"]), ["variable"], "dicionário (a)"), _keyed(_read(b / spec["file"]), ["variable"], "dicionário (b)")
    fields = [c for c in da.columns if c in db.columns and c != "variable"]
    j = da.join(db, on="variable", suffix="@b")
    altered = j.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "@b")) for c in fields]))["variable"].to_list() if fields else []
    names_a, names_b = set(da["variable"]), set(db["variable"])
    found = {"altered": sorted(altered), "added": sorted(names_b - names_a), "removed": sorted(names_a - names_b)}
    declared = {k: sorted(spec.get(k) or []) for k in found}
    return _check("dicionario", _situation(found == declared), "variáveis alteradas, novas e retiradas iguais às listas declaradas", alteradas=found["altered"],
                  novas=found["added"], retiradas=found["removed"], declaradas=declared)


def _compare_scenarios(spec: dict, a: Path, b: Path, labels: dict) -> dict:
    key = spec["key"]
    sa, sb = _keyed(_read(a / spec["file"]), [key], "cenários (a)"), _keyed(_read(b / spec["file"]), [key], "cenários (b)")
    added, removed = sorted(set(sb[key]) - set(sa[key])), sorted(set(sa[key]) - set(sb[key]))
    tolerance = spec.get("tolerance") or {}
    if not tolerance:
        raise LockError("cenários: tolerância obrigatória, por coluna de contagem")
    missing = [c for c in tolerance if c not in sa.columns or c not in sb.columns]
    if missing:
        raise LockError(f"cenários: colunas de contagem ausentes: {missing}")
    exceptions = spec.get("exceptions") or {}
    counts = [pl.col(c).cast(pl.Float64).fill_nan(None) for c in tolerance]  # the CSV copy of the table comes as text
    j = sa.with_columns(counts).join(sb.with_columns(counts), on=key, suffix="@b")
    changed, above = {}, {}
    for r in j.iter_rows(named=True):
        for c, limit in tolerance.items():
            x, y = r[c], r[c + "@b"]
            if x == y:
                continue
            item = {labels["a"]: x, labels["b"]: y}
            changed.setdefault(r[key], {})[c] = item
            if x is None or y is None or abs(y - x) > limit:
                if r[key] not in exceptions:
                    above.setdefault(r[key], {})[c] = item
    ok = added == sorted(spec.get("added") or []) and removed == sorted(spec.get("removed") or []) and not above
    return _check("cenarios", _situation(ok), "contagens dentro da tolerância; cenários novos e retirados iguais às listas declaradas", novos=added, retirados=removed,
                  contagens_alteradas=changed, acima_da_tolerancia=above, tolerancia=tolerance)


def _resolve_cells(cells: pl.DataFrame, causes: list, column_map: dict, key: list, originals: dict, history_columns: list,
                   winsor_divergent: Optional[pl.DataFrame], history_divergent: Optional[pl.DataFrame]) -> pl.DataFrame:
    """tipo, causa and situacao of each changed cell: ordinary cells by cause, winsorized and history cells only by their recalculation."""
    origin = pl.DataFrame([{"coluna": c, "@origem": o} for c, sources in column_map.items() for o in sources], schema={"coluna": pl.String, "@origem": pl.String})
    kind = pl.when(pl.col("coluna").is_in(list(originals))).then(pl.lit(WINSOR)).when(pl.col("coluna").is_in(history_columns)).then(pl.lit(HISTORY)).otherwise(pl.lit(COMMON))
    cells = cells.with_columns(kind.alias("tipo"))
    resolved = [_assign_causes(cells.filter(pl.col("tipo") == COMMON), causes, origin, key)]
    if winsor_divergent is not None:
        resolved.append(_resolve_recalculated(cells.filter(pl.col("tipo") == WINSOR), winsor_divergent, key, "limites_recalculados"))
    if history_divergent is not None:
        resolved.append(_resolve_recalculated(cells.filter(pl.col("tipo") == HISTORY), history_divergent, key, "historico_recalculado"))
    return pl.concat(resolved).sort(key + ["coluna"])


def _cells_check(cells: pl.DataFrame, key: list) -> tuple:
    accepted = pl.col("situacao").is_in([WITH_CAUSE, RECALCULATED])
    bad = cells.filter(~accepted)
    by_cause = {cause: {"celulas": group.height, **_counts(group, "mudanca")} for (cause,), group in cells.filter(accepted).group_by(["causa"])}
    check = _check("celulas", _situation(bad.height == 0), "toda célula alterada com causa por célula, dentro do limite de magnitude", total=cells.height,
                   por_tipo=_counts(cells, "tipo"), por_situacao=_counts(cells, "situacao"), por_mudanca=_counts(cells, "mudanca"),
                   por_causa=dict(sorted(by_cause.items())), por_coluna=_counts(cells, "coluna"),
                   exemplos_sem_causa=bad.select(*key, "coluna", "mudanca", "valor_a", "valor_b", "causa", "situacao").head(30).to_dicts())
    return check, by_cause


def _check_column_map(column_map: dict, a: pl.DataFrame, b: pl.DataFrame, recalculated: set) -> None:
    unknown = sorted(c for c in column_map if c not in a.columns and c not in b.columns)
    forbidden = sorted(c for c in column_map if c in recalculated)
    if unknown or forbidden:
        raise LockError(f"column_map: colunas fora da tabela {unknown}, colunas recalculadas (não aceitas por causa) {forbidden}")


def _validate(cfg: dict) -> None:
    missing, unknown = REQUIRED - set(cfg), set(cfg) - REQUIRED - OPTIONAL
    if missing or unknown:
        raise LockError(f"configuração: chaves ausentes {sorted(missing)}, desconhecidas {sorted(unknown)}")
    labels = cfg["labels"]
    if not isinstance(labels, dict) or not labels.get("a") or not labels.get("b") or labels["a"] == labels["b"]:
        raise LockError("rótulos das versões obrigatórios e diferentes entre si (labels: {a, b})")
    if not cfg["table"].get("file") or not cfg["table"].get("key"):
        raise LockError("table precisa de file e key")


def _write_outputs(paths: dict, result: dict, tables: dict, run_id: str) -> None:
    """Write through a temporary name and read back: an output of this execution or none at all."""
    paths["json"].parent.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        temporary = paths[name].with_suffix(f".{run_id}.tmp")
        frame.with_columns(pl.lit(run_id).alias("execucao")).write_csv(temporary)
        os.replace(temporary, paths[name])
    temporary = paths["json"].with_suffix(f".{run_id}.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    os.replace(temporary, paths["json"])
    if json.loads(paths["json"].read_text("utf8")).get("execucao") != run_id:
        raise LockError(f"saída não escrita nesta execução: {paths['json']}")
    for name, frame in tables.items():
        written = pl.read_csv(paths[name], infer_schema_length=0)
        if written.height != frame.height or (written.height and written["execucao"].unique().to_list() != [run_id]):
            raise LockError(f"saída não escrita nesta execução: {paths[name]}")


def run(config_path) -> dict:
    """Compare the two deliveries of a configuration and write the outputs; the result says ``tudo_ok``. Raises ``LockError`` on a guard."""
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text("utf8"))
    if not cfg.get("output"):
        raise LockError("configuração sem output")
    resolve = lambda p: (config_path.parent / p).resolve()
    folder = resolve(cfg["output"])
    paths = {name: folder / file for name, file in OUTPUTS.items()}
    if any(cfg.get(side) and folder.is_relative_to(resolve(cfg[side])) for side in ("a", "b")):
        raise LockError(f"a saída não pode ficar dentro de uma entrega: {folder}")
    for path in paths.values():  # a previous result never survives this execution
        path.unlink(missing_ok=True)
    _validate(cfg)
    run_id = f"{datetime.now():%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:8]}"
    labels, tolerance = cfg["labels"], {**DEFAULT_TOLERANCE, **(cfg.get("tolerance") or {})}
    a_dir, b_dir = resolve(cfg["a"]), resolve(cfg["b"])
    if a_dir == b_dir and (not cfg.get("null_test") or cfg["causes"] or cfg["row_causes"]):
        raise LockError("entradas iguais só com null_test: true e sem causas")
    deliveries = (a_dir, b_dir)
    file, key = cfg["table"]["file"], cfg["table"]["key"]
    a_raw, b_raw = _read(a_dir / file), _read(b_dir / file)
    schema, common = _compare_schema(a_raw, b_raw, cfg["declared_columns"])
    a, b = _keyed(a_raw, key, f"{file} ({labels['a']})"), _keyed(b_raw, key, f"{file} ({labels['b']})")
    common = [c for c in common if c not in key]
    winsor, history = cfg["winsorization"], cfg["history"]
    winsor_divergent, originals, without_bound = _recalculate_winsor(b, b_dir, winsor, key, tolerance) if winsor else (None, {}, {})
    history_divergent, history_columns = _recalculate_history(b, b_dir, history, key) if history else (None, [])
    column_map = cfg["column_map"]
    _check_column_map(column_map, a, b, set(originals) | set(history_columns))
    causes = _load_causes(cfg, key, set(b.columns), resolve, deliveries, tolerance)
    rows_check, rows, row_frames = _compare_rows(a, b, cfg, key, resolve, deliveries)
    extras = {k for c in causes for k in c["key"]} | ({winsor["date_column"]} if winsor else set())
    cells = _changed_cells(a, b, common, key, sorted(extras - set(key)), tolerance)
    cells = _resolve_cells(cells, causes, column_map, key, originals, history_columns, winsor_divergent, history_divergent)
    cells_check, by_cause = _cells_check(cells, key)
    checks = [schema, rows_check, cells_check]
    waived = lambda code: _check(code, WAIVED, "seção declarada null")
    limits = pl.DataFrame(schema={**{k: pl.String for k in LIMIT_KEY}, "coluna": pl.String})
    if winsor:
        checks.append(_check("recalculo_winsor", _situation(winsor_divergent.height == 0 and not without_bound), "toda cópia winsorizada de B igual a clip(original, lower, upper)",
                             colunas=len(originals), celulas_divergentes=winsor_divergent.height, valores_sem_limite=without_bound, exemplos=winsor_divergent.head(20).to_dicts()))
        moved = {d: f.join(rows.select(*key, "situacao"), on=key) for d, f in row_frames.items()}
        limit_check, limits = _compare_limits(winsor, a_dir, b_dir, tolerance, cells, originals, moved, causes, column_map)
        checks.append(limit_check)
    else:
        checks += [waived("recalculo_winsor"), waived("limites")]
    if history:
        checks.append(_check("recalculo_historico", _situation(history_divergent.height == 0), "colunas de histórico de B iguais à contagem", colunas=history_columns,
                             celulas_divergentes=history_divergent.height, exemplos=history_divergent.head(20).to_dicts()))
    else:
        checks.append(waived("recalculo_historico"))
    checks.append(_compare_dictionary(cfg["dictionary"], a_dir, b_dir) if cfg["dictionary"] else waived("dicionario"))
    checks.append(_compare_scenarios(cfg["scenarios"], a_dir, b_dir, labels) if cfg["scenarios"] else waived("cenarios"))
    entry = lambda folder, frame: {"pasta": str(folder), "tabela_sha256": compute_file_sha256(folder / file), "linhas": frame.height, "colunas": frame.width}
    result = {"execucao": run_id, "rotulos": labels, "entradas": {labels["a"]: entry(a_dir, a), labels["b"]: entry(b_dir, b)}, "tabela": file, "chave": key,
              "tolerancia": tolerance, "fontes_das_causas": {c["name"]: c["files"] for c in causes},
              "causas_sem_celula": sorted(c["name"] for c in causes if c["name"] not in by_cause), "checagens": checks,
              "tudo_ok": all(c["situacao"] != FAIL for c in checks), "configuracao_sha256": compute_file_sha256(config_path),
              "codigo_sha256": compute_file_sha256(Path(__file__))}
    tagged = lambda f: f.with_columns(pl.lit(labels["a"]).alias("rotulo_a"), pl.lit(labels["b"]).alias("rotulo_b"))
    columns = [*key, "coluna", "tipo", "mudanca", "valor_a", "valor_b", "variacao_relativa", "causa", "situacao"]
    _write_outputs(paths, result, {"celulas": tagged(cells.select(columns)), "linhas": tagged(rows), "limites": tagged(limits.drop("variacao_absoluta", strict=False))}, run_id)
    return result


def require(config_path) -> dict:
    """``run``, raising ``LockError`` unless every check passes: the form for a chain of steps."""
    result = run(config_path)
    if not result["tudo_ok"]:
        failed = [c["checagem"] for c in result["checagens"] if c["situacao"] == FAIL]
        raise LockError(f"trava {result['rotulos']['a']} -> {result['rotulos']['b']} falhou: {failed} (execução {result['execucao']})")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Compara duas entregas célula a célula; toda diferença precisa de causa lida fora delas.")
    parser.add_argument("config", help="configuração JSON da trava")
    result = run(parser.parse_args(argv).config)
    print(json.dumps({"execucao": result["execucao"], "rotulos": result["rotulos"], "tudo_ok": result["tudo_ok"],
                      "checagens": {c["checagem"]: c["situacao"] for c in result["checagens"]}}, ensure_ascii=False))
    return 0 if result["tudo_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
