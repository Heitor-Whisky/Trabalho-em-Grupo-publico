"""Painel da geração local: visão geral do catálogo DuckDB, acesso rápido às empresas e camadas de dados."""

import streamlit as st

from ui.components import kpi
from ui.components.company_selector import render_company_selector
from ui.utils import local_data
from ui.utils.formatting import format_brazilian_number
from ui.utils.session import init_session_state, set_selected_ticker


def layer_table(datasets: list[dict], label: str) -> None:
    if not datasets:
        st.info(f"Nenhum arquivo na camada {label}.")
        return
    st.dataframe(
        [{"Conjunto": d["name"], "Linhas": d["rows"], "Tamanho (MB)": d["size_mb"]} for d in datasets],
        hide_index=True,
        column_config={"Linhas": st.column_config.NumberColumn(format="localized"),
                       "Tamanho (MB)": st.column_config.NumberColumn(format="%.2f")},
    )


def render_dashboard_page() -> None:
    """Render home dashboard view."""
    init_session_state()

    st.title("Painel da geração local")
    st.caption("Dados oficiais da CVM e da B3 processados na geração local: visão geral, acesso às empresas e camadas de dados.")

    system_data = local_data.overview(local_data.generation_stamp())
    if system_data.get("errors"):
        st.warning("Alguns conjuntos estão indisponíveis. As contagens abaixo podem estar incompletas; consulte os logs.")
    counts = system_data.get("counts", {})

    kpi.metric_row([
        dict(label="Empresas na base", value=format_brazilian_number(counts.get("companies", 0), decimals=0), help="Cadastro da CVM (FCA e cadastral)"),
        dict(label="Linhas contábeis", value=format_brazilian_number(counts.get("financial_statements", 0), decimals=0), help="DFP e ITR padronizados"),
        dict(label="Cotações diárias", value=format_brazilian_number(counts.get("prices", 0), decimals=0), help="COTAHIST da B3, lote padrão"),
        dict(label="Tamanho do banco", value=f"{format_brazilian_number(system_data.get('storage', {}).get('database_size_mb', 0.0), decimals=1)} MB",
             help="Catálogo DuckDB local"),
    ])
    st.info(
        f"Cobertura local: cotações até {counts.get('prices_max_date')}; demonstrações até {counts.get('financials_max_date')}. "
        "A presença na base não garante uma série histórica completa.",
        icon=":material/calendar_month:",
    )

    with st.container(border=True):
        st.subheader("Acesso rápido", icon=":material/bolt:")
        from marketdata.config import load_config

        sample_tickers = load_config().sample_tickers
        if not sample_tickers:
            st.caption("A configuração não tem papéis de amostra (sample_tickers); use a busca abaixo.")
        else:
            with st.container(horizontal=True, wrap=True):
                for tk in sample_tickers:
                    if st.button(tk, key=f"btn_quick_{tk}", icon=":material/show_chart:"):
                        set_selected_ticker(tk)
                        st.switch_page("app_pages/2_empresa.py")

        active_tk, active_cia = render_company_selector(
            key="dashboard_search_box",
            label="Buscar por ticker, razão social ou CNPJ",
            show_details=True,
        )
        if st.button("Abrir a empresa selecionada", type="primary", icon=":material/arrow_forward:"):
            set_selected_ticker(active_tk)
            st.switch_page("app_pages/2_empresa.py")

    st.subheader("Camadas de dados", icon=":material/layers:")
    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown("**Prata: dados padronizados**")
        layer_table(system_data.get("silver_datasets", []), "prata")
    with col_t2:
        st.markdown("**Ouro: indicadores analíticos**")
        layer_table(system_data.get("gold_datasets", []), "ouro")


render_dashboard_page()
