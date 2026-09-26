"""Company Explorer Page: Cadastral profile, key financial indicators, and synthetic summary."""

import streamlit as st

from marketdata.services.company_service import CompanyService
from marketdata.services.financial_service import FinancialService
from ui.components.company_selector import render_company_selector
from ui.components.financial_table import render_financial_table
from ui.components.metric_card import render_metric_card
from ui.styles import apply_custom_styles
from ui.utils.formatting import (
    format_brazilian_number,
    format_cnpj,
    format_currency,
    format_multiple,
    format_percent,
)
from ui.utils.session import (
    get_selected_ticker,
    init_session_state,
    set_selected_ticker,
)


def render_company_page() -> None:
    """Render single company profile and headline fundamentals view."""
    init_session_state()
    apply_custom_styles()

    st.title("🏢 Explorador de Empresas")

    # 1. Company Selection
    current_tk = get_selected_ticker()
    active_tk, _ = render_company_selector(
        key="company_page_selector",
        label="Buscar e Selecionar Empresa:",
    )

    company_svc = CompanyService()
    header = company_svc.get_company_header(active_tk)

    if not header:
        st.warning(f"Empresa '{active_tk}' não encontrada no catálogo.")
        return

    # 2. Cadastral Header Box
    status = header.get("status", "ATIVO")
    badge_cls = "badge-active" if status == "ATIVO" else "badge-inactive"
    tickers_list = ", ".join(header.get("tickers", [])) or active_tk

    header_html = f"""
    <div class="company-header-box">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div>
                <h2 style="margin: 0; padding: 0;">{header.get('corporate_name', 'N/D')}</h2>
                <div style="color: #8892b0; margin-top: 4px; font-size: 0.95rem;">
                    <strong>Nome Pregão:</strong> {header.get('trade_name', 'N/D')} | 
                    <strong>Tickers B3:</strong> {tickers_list}
                </div>
            </div>
            <div>
                <span class="status-badge {badge_cls}">{status}</span>
            </div>
        </div>
        <div style="margin-top: 12px; font-size: 0.88rem; color: #cbd5e1; display: flex; gap: 24px; flex-wrap: wrap;">
            <div><strong>CNPJ:</strong> {format_cnpj(header.get('cnpj'))}</div>
            <div><strong>Código CVM:</strong> {header.get('cd_cvm', 'N/D')}</div>
            <div><strong>Setor de Atuação:</strong> {header.get('sector', 'N/D')}</div>
        </div>
    </div>
    """
    st.markdown(header_html, unsafe_allow_html=True)

    # 3. Headline Metric Cards
    metrics = company_svc.get_key_metrics_summary(active_tk)
    st.caption(
        "Última versão anual disponível. ROE usa patrimônio de encerramento. EBITDA e múltiplos sem insumos suficientes aparecem como N/D."
    )
    st.caption(
        f"Regime: {'Consolidado' if metrics.get('consolidated') else 'Individual'} • Entrega CVM: {metrics.get('filing_date') or 'não disponível'}"
    )
    ref_year = metrics.get("year", "Último Exercício")

    st.markdown(f"#### Indicadores Fundamentais — Exercício {ref_year}")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        rev = metrics.get("net_revenue")
        rev_yoy = metrics.get("net_revenue_yoy")
        render_metric_card(
            title=(
                "Receita de Intermediação"
                if metrics.get("financial_profile") == "financial_institution"
                else "Receita Líquida"
            ),
            value=format_currency(
                rev / 1_000_000.0 if rev is not None else None,
                decimals=1,
                scale_label="mi",
            ),
            delta=(
                format_percent(rev_yoy, is_fraction=True)
                if rev_yoy is not None
                else None
            ),
            delta_positive=(rev_yoy >= 0) if rev_yoy is not None else None,
            subtitle="vs. Ano Anterior" if rev_yoy is not None else "Anual",
        )

    with col2:
        ebitda = metrics.get("ebitda")
        ebitda_yoy = metrics.get("ebitda_yoy")
        render_metric_card(
            title="EBITDA",
            value=format_currency(
                ebitda / 1_000_000.0 if ebitda is not None else None,
                decimals=1,
                scale_label="mi",
            ),
            delta=(
                format_percent(ebitda_yoy, is_fraction=True)
                if ebitda_yoy is not None
                else None
            ),
            delta_positive=(ebitda_yoy >= 0) if ebitda_yoy is not None else None,
            subtitle="vs. Ano Anterior" if ebitda_yoy is not None else "Anual",
        )

    with col3:
        ni = metrics.get("net_income")
        ni_yoy = metrics.get("net_income_yoy")
        render_metric_card(
            title="Lucro líquido total (3.11)",
            value=format_currency(
                ni / 1_000_000.0 if ni is not None else None,
                decimals=1,
                scale_label="mi",
            ),
            delta=(
                format_percent(ni_yoy, is_fraction=True) if ni_yoy is not None else None
            ),
            delta_positive=(ni_yoy >= 0) if ni_yoy is not None else None,
            subtitle="vs. Ano Anterior" if ni_yoy is not None else "Anual",
        )

    with col4:
        roe = metrics.get("roe")
        roe_delta = metrics.get("roe_delta_pp")
        render_metric_card(
            title="ROE",
            value=(
                format_percent(roe, is_fraction=True, show_sign=False)
                if roe is not None
                else "N/D"
            ),
            delta=f"{roe_delta:+.1f} p.p." if roe_delta is not None else None,
            delta_positive=(roe_delta >= 0) if roe_delta is not None else None,
            subtitle="Retorno s/ Patrimônio",
        )

    with col5:
        nd_ebitda = metrics.get("net_debt_ebitda")
        render_metric_card(
            title="Dív. Líq / EBITDA",
            value=format_multiple(nd_ebitda, decimals=2),
            subtitle="Alavancagem Financeira",
        )

    # 4. Action Buttons
    col_a1, col_a2, _ = st.columns([2, 2, 4])
    with col_a1:
        if st.button(
            "📑 Ver Demonstrações Detalhadas", use_container_width=True, type="primary"
        ):
            set_selected_ticker(active_tk)
            st.switch_page("pages/3_demonstracoes.py")
    with col_a2:
        if st.button("📈 Ver Histórico de Cotações", use_container_width=True):
            set_selected_ticker(active_tk)
            st.switch_page("pages/4_cotacoes.py")

    st.markdown("---")

    # 5. Tabbed Deep-Dive
    tab1, tab2 = st.tabs(
        ["📋 Demonstração do Resultado Sintética", "⚖️ Balanço Patrimonial Sintético"]
    )

    fin_svc = FinancialService()

    with tab1:
        dre_matrix = fin_svc.get_statement_matrix(
            ticker=active_tk,
            statement_type="DRE",
            frequency="annual",
            scale="millions",
        )
        render_financial_table(dre_matrix, show_export=False)

    with tab2:
        bp_matrix = fin_svc.get_statement_matrix(
            ticker=active_tk,
            statement_type="BPA",
            frequency="annual",
            scale="millions",
        )
        render_financial_table(bp_matrix, show_export=False)


render_company_page()
