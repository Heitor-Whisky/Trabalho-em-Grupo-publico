"""Leitura da entrega vigente da pesquisa (ENTREGA_FINAL/catalogo.json) para a interface.

O catálogo lista os caminhos canônicos (painel, base didática, Excel, auditoria). Os caminhos são relativos à raiz do projeto.
Variáveis de ambiente: MARKETDATA_PROJECT_ROOT (raiz) e MARKETDATA_CATALOG (arquivo do catálogo), usadas pelos testes.
Nada aqui escreve arquivos; as leituras de Parquet são preguiçosas (scan_parquet) e as de JSON são cacheadas pelo mtime.
Arquivo ausente e arquivo inválido são estados diferentes: read_json, load_catalog e read_csv devolvem None nos dois, e catalog_problem e
csv_problem dizem por que um arquivo que existe não pôde ser lido, para a página não mostrar "não encontrado" no lugar de um erro.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import polars as pl
import streamlit as st

from marketdata.utils.dates import date_expr
from marketdata.utils.paths import localizar

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
# campos da chave main_specification do catálogo; uma entrega sem a chave abre na especificação principal adotada desde a v15.5
MAIN_SPECIFICATION = dict(sample="desde_2012", dependent="retorno", winsorization="1_99", variant="base", t_panel="t_duplo (Cameron-Gelbach-Miller)",
                          t_fama_macbeth="Newey-West 1", p_value="Student t, G - 1")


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
def _read_json(path: str, mtime: float) -> tuple[Any, Optional[str]]:
    """(conteúdo, problema); um arquivo ausente não é um problema, só não tem conteúdo."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig")), None
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError) as exc:
        return None, str(exc)


def read_json(path: Path) -> Optional[dict]:
    """JSON cached by modification time (None when absent or invalid)."""
    return _read_json(str(path), _mtime(path))[0]


def load_catalog() -> Optional[dict]:
    catalog = read_json(catalog_path())
    return catalog if isinstance(catalog, dict) else None


def catalog_problem() -> Optional[str]:
    """Why the catalog exists and cannot be used (invalid JSON, unreadable file, not an object); None when it is valid or absent."""
    path = catalog_path()
    content, problem = _read_json(str(path), _mtime(path))
    if problem is None and content is not None and not isinstance(content, dict):
        return "o conteúdo não é um objeto JSON"
    return problem


def show_catalog_problem() -> bool:
    """Erro na página quando o catálogo existe e não pode ser usado; True se mostrou, para ela não dizer também "não encontrado"."""
    problem = catalog_problem()
    if problem is None:
        return False
    st.error(f"O catálogo da entrega ({display_path(catalog_path())}) existe, mas não pôde ser lido: {problem}. "
             "As páginas da pesquisa ficam sem dados até o arquivo ser corrigido.", icon=":material/error:")
    return True


def resolve(relative: Optional[str]) -> Optional[Path]:
    """Catalog path (relative to the project root) as an absolute path; None for empty values."""
    if not relative or not isinstance(relative, str) or "(" in relative:
        return None
    path = Path(relative)
    # data/x ou versionado/x onde estiver; numa pasta mista, cada arquivo de dentro se acha com localizar (marketdata.utils.paths)
    return path if path.is_absolute() else localizar(path, project_root())


def catalog_file(key: str) -> Optional[Path]:
    catalog = load_catalog() or {}
    return resolve(catalog.get(key))


def didactic_base() -> Optional[Path]:
    return catalog_file("didactic_base")


def main_specification() -> dict:
    """Especificação principal da entrega (chave main_specification do catálogo), completada com a padrão nos campos ausentes."""
    return {**MAIN_SPECIFICATION, **((load_catalog() or {}).get("main_specification") or {})}


def estimation_folders() -> dict[str, Path]:
    """Estimation outputs of the main sample (catalog keys estimation_results and same_sample_comparison)."""
    catalog = load_catalog() or {}
    found = {}
    for key, label in (("estimation_results", "Estimação"), ("same_sample_comparison", "Básico × ampliado na mesma amostra")):
        path = resolve(catalog.get(key))
        if path is not None and path.is_dir():
            found[label] = path
    return found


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
def _read_csv(path: str, mtime: float) -> tuple[Optional[pl.DataFrame], Optional[str]]:
    try:
        return pl.read_csv(path, infer_schema_length=10000), None
    except (OSError, pl.exceptions.PolarsError) as exc:
        return None, str(exc)


def read_csv(path: Optional[Path]) -> Optional[pl.DataFrame]:
    """CSV cached by modification time (None when absent or unreadable; csv_problem tells them apart)."""
    if path is None or not path.is_file():
        return None
    return _read_csv(str(path), _mtime(path))[0]


def csv_problem(path: Optional[Path]) -> Optional[str]:
    """Why a CSV that exists could not be read; None when it is absent or readable."""
    if path is None or not path.is_file():
        return None
    return _read_csv(str(path), _mtime(path))[1]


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
