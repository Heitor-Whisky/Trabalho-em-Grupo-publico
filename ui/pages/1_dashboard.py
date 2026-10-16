"""Home Dashboard Page: System overview, quick access, and database diagnostics."""

import streamlit as st

from marketdata.services.company_service import CompanyService
from marketdata.services.update_service import UpdateService
from ui.components.company_selector import render_company_selector
from ui.components.metric_card import render_metric_card
from ui.styles import apply_custom_styles
from ui.utils.formatting import format_brazilian_number
from ui.utils.session import init_session_state, set_selected_ticker


def _generation_stamp() -> str:
    """Current generation and manifest mtime: the overview is recomputed only when the generation changes."""
    from marketdata.config import load_config

    manifest = load_config().storage.gold_dir.parent / "manifest.json"
    try:
        return f"{manifest}:{manifest.stat().st_mtime}"
    except OSError:
        return str(manifest)


@st.cache_data(show_spinner="Lendo a geração local…", ttl=600)
def _cached_overview(stamp: str) -> dict:
    return UpdateService().get_system_overview()


def render_dashboard_page() -> None:
    """Render home dashboard view."""
    init_session_state()
    apply_custom_styles()

    st.title("🏛️ Terminal de Dados Financeiros — B3 & CVM")
    st.caption(
        "Infraestrutura local de alta performance com dados oficiais para análise de ações e demonstrações contábeis."
    )

    # 1. Headline System KPIs
    system_data = _cached_overview(_generation_stamp())
    if system_data.get("errors"):
        st.warning(
            "Alguns conjuntos estão indisponíveis. As contagens abaixo podem estar incompletas; consulte os logs."
        )
    counts = system_data.get("counts", {})

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            title="Companhias na Base",
            value=format_brazilian_number(counts.get("companies", 0), decimals=0),
            subtitle="CVM FCA / Cadastral",
        )
    with col2:
        render_metric_card(
            title="Linhas Contábeis",
            value=format_brazilian_number(
                counts.get("financial_statements", 0), decimals=0
            ),
            subtitle="DFP & ITR Padronizadas",
        )
    with col3:
        render_metric_card(
            title="Cotações Diárias",
            value=format_brazilian_number(counts.get("prices", 0), decimals=0),
            subtitle="B3 COTAHIST Lote Padrão",
        )
    with col4:
        db_size = system_data.get("storage", {}).get("database_size_mb", 0.0)
        render_metric_card(
            title="Tamanho do Banco",
            value=f"{format_brazilian_number(db_size, decimals=1)} MB",
            subtitle="DuckDB Local Catalog",
        )

    st.markdown("---")

    st.info(
        f"Cobertura local: cotações até {counts.get('prices_max_date')}; demonstrações até {counts.get('financials_max_date')}. A presença na base não garante uma série histórica completa."
    )
    # 2. Quick Access Tickers
    st.subheader("⚡ Acesso Rápido a Empresas Cobertas")
    from marketdata.config import load_config

    sample_tickers = load_config().sample_tickers
    cols_sample = st.columns(len(sample_tickers))

    for col, tk in zip(cols_sample, sample_tickers):
        with col:
            if st.button(f"📈 {tk}", use_container_width=True, key=f"btn_quick_{tk}"):
                set_selected_ticker(tk)
                st.switch_page("pages/2_empresa.py")

    # 3. Global Search
    st.subheader("🔍 Buscar Empresa ou Ação")
    active_tk, active_cia = render_company_selector(
        key="dashboard_search_box",
        label="Digite o Ticker, Razão Social ou CNPJ:",
        show_details=True,
    )

    if st.button("Explorar Empresa Selecionada ➡️", type="primary"):
        set_selected_ticker(active_tk)
        st.switch_page("pages/2_empresa.py")

    st.markdown("---")

    # 4. Storage & Integrity Summary
    st.subheader("📊 Cobertura dos Dados na Infraestrutura Local")
    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown("##### Camada Prata (Silver — Dados Padronizados)")
        silver_list = system_data.get("silver_datasets", [])
        if silver_list:
            st.dataframe(
                [
                    {
                        "Conjunto": d["name"],
                        "Linhas": format_brazilian_number(d["rows"], decimals=0),
                        "Tamanho (MB)": format_brazilian_number(
                            d["size_mb"], decimals=2
                        ),
                    }
                    for d in silver_list
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Nenhum arquivo na camada Silver.")

    with col_t2:
        st.markdown("##### Camada Ouro (Gold — Indicadores Analíticos)")
        gold_list = system_data.get("gold_datasets", [])
        if gold_list:
            st.dataframe(
                [
                    {
                        "Conjunto": d["name"],
                        "Linhas": format_brazilian_number(d["rows"], decimals=0),
                        "Tamanho (MB)": format_brazilian_number(
                            d["size_mb"], decimals=2
                        ),
                    }
                    for d in gold_list
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Nenhum arquivo na camada Gold.")


render_dashboard_page()
