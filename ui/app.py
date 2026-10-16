"""Main Streamlit Application Entrypoint for the B3 & CVM Financial Terminal."""

from pathlib import Path
import sys
import streamlit as st

# Ensure workspace root is in sys.path
workspace_root = Path(__file__).resolve().parent.parent
if str(workspace_root) not in sys.path:
    sys.path.insert(0, str(workspace_root))

from ui.styles import apply_custom_styles
from ui.utils.session import get_selected_ticker, init_session_state

st.set_page_config(
    page_title="B3 & CVM Terminal Financeiro",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
apply_custom_styles()

# Sidebar Header Branding
st.sidebar.markdown(
    """
    <div style="padding: 6px 0 16px 0; border-bottom: 1px solid rgba(128,128,128,0.2); margin-bottom: 14px;">
        <h2 style="margin: 0; font-size: 1.3rem;">🏛️ B3 & CVM Terminal</h2>
        <div style="font-size: 0.8rem; color: #8892b0; margin-top: 3px;">
            CVM · B3 · Yahoo opcional
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Active Ticker Context in Sidebar
current_tk = get_selected_ticker()
st.sidebar.markdown(
    f"""
    <div style="background-color: rgba(59, 130, 246, 0.1); border: 1px solid rgba(59, 130, 246, 0.25); border-radius: 6px; padding: 10px 14px; margin-bottom: 16px;">
        <div style="font-size: 0.72rem; text-transform: uppercase; color: #8892b0; font-weight: 600;">Ativo em Foco</div>
        <div style="font-size: 1.25rem; font-weight: 700; color: #60a5fa;">{current_tk}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Define Multi-page Navigation
pages = {
    "Pesquisa": [st.Page("pages/00_entrega.py", title="Entrega atual", icon="🎓", default=True),
                 st.Page("pages/11_explorar.py", title="Explorar base e painel", icon="🔍"),
                 st.Page("pages/12_resultados.py", title="Resultados do estudo", icon="📐"),
                 st.Page("pages/13_tarefas.py", title="Tarefas", icon="⏱️")],
    "Extração": [st.Page("pages/0_extrair.py", title="Extrair e exportar", icon="📥"),
                 st.Page("pages/9_controles_contabeis.py", title="Consistência das contas", icon="🔎")],
    "Visão Geral (geração local)": [
        st.Page("pages/1_dashboard.py", title="Painel da geração local", icon="🏛️"),
        st.Page("pages/2_empresa.py", title="Explorar Empresa", icon="🏢"),
    ],
    "Análise Financeira": [
        st.Page(
            "pages/3_demonstracoes.py", title="Demonstrações (DRE/BP/DFC)", icon="📑"
        ),
        st.Page("pages/4_cotacoes.py", title="Cotações de Mercado", icon="📈"),
    ],
    "Ferramentas": [
        st.Page("pages/10_derivados.py", title="Cenários de comparabilidade", icon="🧮"),
        st.Page("pages/8_liquidez_eventos.py", title="Liquidez e eventos", icon="📊"),
        st.Page("pages/7_referencia.py", title="Referência e pesquisa", icon="📋"),
        st.Page("pages/5_exportacao.py", title="Central de Exportação", icon="📦"),
        st.Page("pages/6_atualizacao.py", title="Atualização da Base", icon="⚙️"),
    ],
}

pg = st.navigation(pages)
try:
    pg.run()
except Exception as exc:
    import logging

    logging.getLogger(__name__).exception("Page failed")
    st.error(f"Não foi possível carregar esta página: {exc}")
    st.info(
        "Em uma instalação nova, use Atualização da Base ou execute python -m marketdata rebuild-local quando já houver arquivos brutos."
    )
