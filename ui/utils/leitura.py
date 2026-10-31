"""A camada de leitura nas páginas Consultar: um leitor por sessão do servidor, respostas em cache e os erros da consulta como aviso, sem rastro de exceção."""
from __future__ import annotations

from typing import Callable, Optional

import polars as pl
import streamlit as st

from marketdata.fundamentals import Fundamentals, IdentifierError, IndicatorError, QueryError, ReleaseError
from marketdata.fundamentals.workbook import company_workbook, screen_workbook

EXPECTED = (IdentifierError, IndicatorError, QueryError, ReleaseError)  # ReleaseError: um arquivo do release falta nesta instalação
DEFAULT_SCREEN = ["roe_total_ttm", "ebit_margin_ttm", "net_debt_ebitda_approx", "cfo_margin", "revenue_ttm_yoy"]


@st.cache_resource(show_spinner=False)
def reader() -> Fundamentals:
    return Fundamentals()


def available() -> Optional[Fundamentals]:
    """O leitor, ou None com um aviso quando esta instalação não tem o release."""
    try:
        return reader()
    except (ReleaseError, FileNotFoundError, OSError) as exc:
        st.info(f"O release v17 não está disponível nesta instalação: {exc}", icon=":material/info:")
        return None


def guarded(call: Callable):
    """O resultado, ou None com a mensagem da consulta: empresa ambígua, data inválida, expressão recusada ou arquivo ausente são respostas, não falhas."""
    try:
        return call()
    except EXPECTED as exc:
        st.warning(str(exc), icon=":material/warning:")
        return None


@st.cache_data(show_spinner=False, max_entries=64)
def sheet(company: str, as_of: Optional[str]):
    return reader().company_sheet(company, as_of=as_of)


@st.cache_data(show_spinner=False, max_entries=64)
def series(company: str, variables: tuple, as_of: Optional[str]) -> pl.DataFrame:
    return reader().series(company, list(variables), as_of=as_of).data


@st.cache_data(show_spinner=False, max_entries=64)
def origin(company: str, reference: str, variable: str) -> pl.DataFrame:
    return reader().provenance(company, reference, variable).data


@st.cache_data(show_spinner=False, max_entries=64)
def cut(variables: tuple, as_of: str, max_age: Optional[int]) -> pl.DataFrame:
    return reader().cross_section(list(variables), as_of=as_of, max_age_days=max_age).data


@st.cache_data(show_spinner=False, max_entries=64)
def multiples(on: str) -> pl.DataFrame:
    return reader().multiples(on).data


@st.cache_data(show_spinner=False, max_entries=16)
def company_excel(company: str, as_of: Optional[str]) -> bytes:
    return company_workbook(reader(), company, as_of)


@st.cache_data(show_spinner=False, max_entries=16)
def screen_excel(frame: pl.DataFrame, note: str) -> bytes:
    return screen_workbook(frame, note, reader().release.name)
