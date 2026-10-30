"""Ponto de entrada da interface: painel do mestrado quando há o catálogo da pesquisa, extrator de dados quando não há."""

from pathlib import Path
import sys
import streamlit as st

# Ensure workspace root is in sys.path
workspace_root = Path(__file__).resolve().parent.parent
if str(workspace_root) not in sys.path:
    sys.path.insert(0, str(workspace_root))

from ui import navigation
from ui.utils.delivery import catalog_problem, load_catalog
from ui.utils.session import get_selected_ticker, init_session_state

# um catálogo inválido continua no modo da pesquisa: o erro aparece nas páginas dela, e o menu não troca em silêncio para o do extrator
has_catalog = bool(load_catalog()) or catalog_problem() is not None
st.set_page_config(
    page_title="Painel do mestrado — B3 e CVM" if has_catalog else "Extrator de dados CVM e B3",
    page_icon=":material/school:" if has_catalog else ":material/cloud_download:",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()

sections, files = navigation.build(has_catalog)
pg = st.navigation(sections, expanded=True)  # todos os grupos abertos (sem "View more")

page_file = files.get(getattr(pg, "title", None))

with st.sidebar:
    st.caption("Painel do mestrado · CVM, B3 e Yahoo" if has_catalog else "Extrator de dados · CVM, B3 e Yahoo")
    if page_file in navigation.TICKER_PAGES:
        with st.container(border=True):
            st.metric("Ativo em foco", get_selected_ticker())

try:
    pg.run()
except Exception as exc:
    import logging

    logging.getLogger(__name__).exception("Page failed")
    st.error(f"Não foi possível carregar esta página: {exc}")
    st.info(navigation.failure_hint(page_file, has_catalog))
