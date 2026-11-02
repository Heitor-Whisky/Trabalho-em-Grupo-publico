"""A camada de leitura nas páginas Consultar: um leitor por release e por sessão do servidor, respostas em cache e os erros da consulta como aviso, sem rastro de exceção.

O release começa na v17, a âncora. Um release vivo é escolha explícita, e as páginas mostram a fila de curadoria dele: linhas que nenhuma regra feita à mão revisou."""
from __future__ import annotations

from typing import Callable, Optional

import polars as pl
import streamlit as st

from marketdata.fundamentals import Fundamentals, IdentifierError, IndicatorError, QueryError, ReleaseError
from marketdata.fundamentals.release import ANCHOR, list_releases
from marketdata.fundamentals.workbook import company_workbook, screen_workbook

EXPECTED = (IdentifierError, IndicatorError, QueryError, ReleaseError)  # ReleaseError: um arquivo do release falta nesta instalação
DEFAULT_SCREEN = ["roe_total_ttm", "ebit_margin_ttm", "net_debt_ebitda_approx", "cfo_margin", "revenue_ttm_yoy"]


RELEASE_KEY = "release_escolhido"


@st.cache_resource(show_spinner=False)
def reader(release: str = ANCHOR) -> Fundamentals:
    return Fundamentals(release)


def choose() -> str:
    """O seletor de release, o mesmo nas páginas Consultar. Começa na v17."""
    names = list_releases()
    labels = {ANCHOR: f"{ANCHOR} (âncora congelada)"} | ({names[1]: f"{names[1]} (mais recente)"} if len(names) > 1 else {})
    if st.session_state.get(RELEASE_KEY) not in names:
        st.session_state[RELEASE_KEY] = ANCHOR
    return st.selectbox("Release", names, key=RELEASE_KEY, format_func=lambda n: labels.get(n, n), width=260,
                        help="A v17 nunca muda. Um release vivo traz documentos novos que ainda não passaram pela curadoria feita à mão.")


def available(release: str = ANCHOR) -> Optional[Fundamentals]:
    """O leitor, ou None com um aviso quando esta instalação não tem o release."""
    try:
        return reader(release)
    except (ReleaseError, FileNotFoundError, OSError) as exc:
        st.info(f"O release {release} não está disponível nesta instalação: {exc}", icon=":material/info:")
        return None


@st.cache_data(show_spinner=False, max_entries=16)
def pending(release: str) -> Optional[pl.DataFrame]:
    """A fila de curadoria do release, ou None na v17, que não tem fila."""
    try:
        return pl.read_parquet(reader(release).release.path("curation"))
    except ReleaseError:
        return None


def guarded(call: Callable):
    """O resultado, ou None com a mensagem da consulta: empresa ambígua, data inválida, expressão recusada ou arquivo ausente são respostas, não falhas."""
    try:
        return call()
    except EXPECTED as exc:
        st.warning(str(exc), icon=":material/warning:")
        return None


@st.cache_data(show_spinner=False, max_entries=64)
def sheet(release: str, company: str, as_of: Optional[str]):
    return reader(release).company_sheet(company, as_of=as_of)


@st.cache_data(show_spinner=False, max_entries=64)
def series(release: str, company: str, variables: tuple, as_of: Optional[str]) -> pl.DataFrame:
    return reader(release).series(company, list(variables), as_of=as_of).data


@st.cache_data(show_spinner=False, max_entries=64)
def origin(release: str, company: str, reference: str, variable: str) -> pl.DataFrame:
    return reader(release).provenance(company, reference, variable).data


@st.cache_data(show_spinner=False, max_entries=64)
def cut(release: str, variables: tuple, as_of: str, max_age: Optional[int]) -> pl.DataFrame:
    return reader(release).cross_section(list(variables), as_of=as_of, max_age_days=max_age).data


@st.cache_data(show_spinner=False, max_entries=64)
def multiples(release: str, on: str) -> pl.DataFrame:
    return reader(release).multiples(on).data


@st.cache_data(show_spinner=False, max_entries=16)
def company_excel(release: str, company: str, as_of: Optional[str]) -> bytes:
    return company_workbook(reader(release), company, as_of)


@st.cache_data(show_spinner=False, max_entries=16)
def screen_excel(release: str, frame: pl.DataFrame, note: str) -> bytes:
    return screen_workbook(frame, note, reader(release).release.name)
