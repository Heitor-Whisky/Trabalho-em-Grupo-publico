"""Leitura da entrega vigente da pesquisa (ENTREGA_FINAL/catalogo.json) para a interface.

O catálogo lista os caminhos canônicos (painel, base didática, Excel, auditoria). Os caminhos são relativos à raiz do projeto.
Variáveis de ambiente: MARKETDATA_PROJECT_ROOT (raiz) e MARKETDATA_CATALOG (arquivo do catálogo), usadas pelos testes.
Nada aqui escreve arquivos; as leituras de Parquet são preguiçosas (scan_parquet) e as de JSON são cacheadas pelo mtime.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import polars as pl
import streamlit as st

from marketdata.utils.dates import date_expr

DEFAULT_ROOT = Path(__file__).resolve().parents[2]


def project_root() -> Path:
    return Path(os.environ.get("MARKETDATA_PROJECT_ROOT", DEFAULT_ROOT))


def catalog_path() -> Path:
    return Path(os.environ.get("MARKETDATA_CATALOG", project_root() / "ENTREGA_FINAL" / "catalogo.json"))


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


@st.cache_data(show_spinner=False)
def _read_json(path: str, mtime: float) -> Optional[dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def read_json(path: Path) -> Optional[dict]:
    """JSON cached by modification time (None when absent or invalid)."""
    return _read_json(str(path), _mtime(path))


def load_catalog() -> Optional[dict]:
    return read_json(catalog_path())


def resolve(relative: Optional[str]) -> Optional[Path]:
    """Catalog path (relative to the project root) as an absolute path; None for empty values."""
    if not relative or not isinstance(relative, str) or "(" in relative:
        return None
    path = Path(relative)
    return path if path.is_absolute() else project_root() / path


def catalog_file(key: str) -> Optional[Path]:
    catalog = load_catalog() or {}
    return resolve(catalog.get(key))


def didactic_base() -> Optional[Path]:
    return catalog_file("didactic_base")


def estimation_folders(base: Optional[Path] = None, scenario: str = "principal") -> dict[str, Path]:
    """Estimation outputs for a sample: catalog keys of the scenario, else (main sample) the folder named after the base version."""
    catalog = load_catalog() or {}
    keys = SCENARIO_KEYS.get(scenario, SCENARIO_KEYS["principal"])
    found = {}
    for key, label in ((keys["estimation"], "Estimação"), (keys.get("same_sample"), "Básico × ampliado na mesma amostra")):
        path = resolve(catalog.get(key)) if key else None
        if path is not None and path.is_dir():
            found[label] = path
    if found or scenario != "principal":
        return found
    root = project_root() / "data" / "audits" / "estimacao_v11_20261004"
    if not root.is_dir():
        return {}
    name = (base or didactic_base() or Path("")).name  # e.g. mestrado_didatico_v11_3_1_20261016
    version = "_".join(name.replace("mestrado_didatico_", "").split("_")[:-1]) if name.startswith("mestrado_didatico_") else ""
    candidates = [version]
    if version.count("_") >= 2:  # v11_3_1 has the data (and results) of v11_3
        candidates.append("_".join(version.split("_")[:2]))
    for v in candidates:
        if v and (root / v).is_dir():
            found["Estimação"] = root / v
            if (root / f"{v}_mesma_amostra").is_dir():
                found["Básico × ampliado na mesma amostra"] = root / f"{v}_mesma_amostra"
            break
    return found


SCENARIO_KEYS = {
    "principal": dict(label="Amostra principal", base="didactic_base", estimation="estimation_results", same_sample="same_sample_comparison"),
    "criterios_anteriores": dict(label="Critérios anteriores (cenário conjunto)", base="joint_previous_criteria_base",
                                 estimation="joint_previous_criteria_estimation", same_sample=None),
}


def research_scenarios() -> dict[str, dict[str, Any]]:
    """Amostras da entrega com base didática no catálogo: a principal e, quando houver, o cenário conjunto dos critérios anteriores."""
    catalog = load_catalog() or {}
    found = {}
    for name, keys in SCENARIO_KEYS.items():
        base = resolve(catalog.get(keys["base"]))
        if base is not None and base.is_dir():
            found[name] = dict(label=keys["label"], base=base)
    return found


def criteria_comparison() -> Optional[Path]:
    """CSV da comparação entre a amostra principal e o cenário dos critérios anteriores (mesmas especificações)."""
    path = catalog_file("joint_previous_criteria_comparison")
    return path if path is not None and path.is_file() else None


def display_path(path: Optional[Path]) -> str:
    """Path relative to the project root when inside it (shorter on screen), else the absolute path."""
    if path is None:
        return "—"
    try:
        return str(Path(path).relative_to(project_root())).replace("\\", "/")
    except ValueError:
        return str(path)


def delivery_items() -> list[dict[str, Any]]:
    """Main deliverables with their status and headline counts from manifest/summary files."""
    catalog = load_catalog() or {}
    items = []
    base = resolve(catalog.get("didactic_base"))
    if base is not None:
        summary = read_json(base / "summary.json") or {}
        common = (summary.get("complete_by_feature_set") or {}).get("ampliado")
        items.append(dict(name="Base didática (amostra principal)", path=base, exists=base.is_dir(),
                          detail=(f"{summary.get('observations', 0):,} observações · {summary.get('companies', 0)} empresas"
                                  + (f" · comum {common:,}" if common else "")).replace(",", ".") if summary else "",
                          readme=next(iter(sorted(base.glob("LEIA_ME*.md"))), None) if base.is_dir() else None))
    panel = resolve(catalog.get("panel"))
    if panel is not None:
        manifest = read_json(panel.parent / "manifest.json") or {}
        items.append(dict(name="Painel contábil", path=panel, exists=panel.is_file(),
                          detail=(f"{manifest.get('rows', 0):,} linhas · {manifest.get('companies', 0)} empresas · {manifest.get('columns', 0)} colunas").replace(",", ".")
                          if manifest else "", readme=resolve(catalog.get("report"))))
    for key, label in (("excel", "Excel do painel"), ("study_workbook", "Planilha de leitura do estudo")):
        path = resolve(catalog.get(key))
        if path is not None:
            items.append(dict(name=label, path=path, exists=path.is_file(), detail=f"{path.stat().st_size / 1e6:.1f} MB".replace(".", ",") if path.is_file() else "", readme=None))
    audit = resolve(catalog.get("latest_audit"))
    if audit is not None:
        items.append(dict(name="Última auditoria independente", path=audit, exists=audit.is_file(), detail="", readme=audit))
    return items


def sandbox_generation() -> Optional[dict]:
    """The local generation (data/current.json) behind the pages of the Dados locais group; flagged when it is a small sample."""
    return _sandbox_generation(os.environ.get("MARKETDATA_CONFIG", ""))


@st.cache_data(ttl=60, show_spinner=False)
def _sandbox_generation(config_env: str) -> Optional[dict]:
    """Cached for 60 s per configuration: loading the configuration takes about 1.5 s and the home page reads it on every rerun."""
    try:
        from marketdata.config import load_config
        cfg = load_config()
    except Exception:  # configuration errors are shown by the pages themselves
        return None
    manifest = read_json(cfg.storage.gold_dir.parent / "manifest.json") or {}
    tickers = manifest.get("sample_tickers") or manifest.get("tickers") or getattr(cfg, "sample_tickers", []) or []
    return dict(generation=cfg.storage.gold_dir.parent.name, tickers=list(tickers), small=0 < len(tickers) <= 20)


@st.cache_data(show_spinner=False)
def _schema(path: str, mtime: float) -> list[tuple[str, str]]:
    return [(name, str(dtype)) for name, dtype in pl.scan_parquet(path).collect_schema().items()]


def parquet_schema(path: Path) -> list[tuple[str, str]]:
    return _schema(str(path), _mtime(path))


@st.cache_data(show_spinner=False)
def _distinct(path: str, mtime: float, columns: tuple[str, ...]) -> pl.DataFrame:
    return pl.scan_parquet(path).select(list(columns)).unique().sort(list(columns)).collect()


def distinct(path: Path, columns: list[str]) -> pl.DataFrame:
    return _distinct(str(path), _mtime(path), tuple(columns))


@st.cache_data(show_spinner=False)
def _read_csv(path: str, mtime: float) -> Optional[pl.DataFrame]:
    try:
        return pl.read_csv(path, infer_schema_length=10000)
    except (OSError, pl.exceptions.PolarsError):
        return None


def read_csv(path: Optional[Path]) -> Optional[pl.DataFrame]:
    """CSV cached by modification time (None when absent or unreadable)."""
    if path is None or not path.is_file():
        return None
    return _read_csv(str(path), _mtime(path))


@st.cache_data(show_spinner=False, max_entries=8)
def _read_parquet(path: str, mtime: float) -> pl.DataFrame:
    return pl.read_parquet(path)


def read_parquet_small(path: Path) -> pl.DataFrame:
    """Whole Parquet file cached by modification time; only for small tables (bundles, events, summaries)."""
    return _read_parquet(str(path), _mtime(path))


@st.cache_data(show_spinner=False, max_entries=64)
def _sha256(path: str, mtime: float, size: int) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_sha256(path: Path) -> str:
    """SHA-256 of a file, computed once per path, modification time and size."""
    return _sha256(str(path), _mtime(path), path.stat().st_size)


@st.cache_data(show_spinner=False)
def _date_bounds(path: str, mtime: float, column: str) -> tuple:
    frame = pl.scan_parquet(path)
    value = date_expr(column, frame.collect_schema()[column])
    return frame.select(value.min().alias("lo"), value.max().alias("hi")).collect().row(0)


def date_bounds(path: Path, column: str) -> tuple:
    """(first, last) date of a column, cached by modification time."""
    return _date_bounds(str(path), _mtime(path), column)
