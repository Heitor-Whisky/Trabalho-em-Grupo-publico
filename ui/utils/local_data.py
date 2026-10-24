"""Leituras cacheadas da geração local (data/current.json → gold/silver/manifest.json), usadas pelas páginas do grupo Dados locais.

Cada leitura é refeita só quando a geração ou o arquivo mudam (chave = caminho + data de modificação).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import streamlit as st


def _config():
    from marketdata.config import load_config
    return load_config()


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


def generation_stamp() -> str:
    """Current generation and manifest mtime: the overview is recomputed only when the generation changes."""
    manifest = _config().storage.gold_dir.parent / "manifest.json"
    return f"{manifest}:{_mtime(manifest)}"


@st.cache_data(show_spinner="Lendo a geração local…", ttl=600)
def overview(stamp: str) -> dict:
    from marketdata.services.update_service import UpdateService
    return UpdateService().get_system_overview()


def manifest() -> Optional[dict]:
    path = _config().storage.gold_dir.parent / "manifest.json"
    return _manifest(str(path), _mtime(path))


@st.cache_data(show_spinner=False)
def _manifest(path: str, mtime: float) -> Optional[dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def conflicts():
    path = _config().storage.silver_dir / "financial_conflicts.parquet"
    return _conflicts(str(path), _mtime(path)) if path.is_file() else None


@st.cache_data(show_spinner=False)
def _conflicts(path: str, mtime: float):
    import polars as pl
    return pl.read_parquet(path)


@st.cache_data(show_spinner="Conferindo a equação patrimonial…")
def balance_check(path: str, mtime: float) -> dict:
    import polars as pl
    from marketdata.validation.financials import validate_balance_sheet_equation
    return validate_balance_sheet_equation(pl.read_parquet(path)).summary()


@st.cache_data(show_spinner="Conferindo as cotações…")
def prices_check(path: str, mtime: float) -> dict:
    import polars as pl
    from marketdata.validation.prices import validate_prices_dataframe
    return validate_prices_dataframe(pl.read_parquet(path)).summary()


def file_checks() -> dict[str, Optional[dict]]:
    """Resumos das verificações da geração atual (None quando o arquivo não existe)."""
    cfg = _config()
    fund, prices = cfg.storage.gold_dir / "fundamentals.parquet", cfg.storage.silver_dir / "prices_daily.parquet"
    return dict(balance=balance_check(str(fund), _mtime(fund)) if fund.is_file() else None,
                prices=prices_check(str(prices), _mtime(prices)) if prices.is_file() else None)
