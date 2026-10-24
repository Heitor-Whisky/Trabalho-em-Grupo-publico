"""Empresa: cadastro, indicadores do último exercício e demonstrações sintéticas da geração local."""

import streamlit as st

from marketdata.services.company_service import CompanyService
from marketdata.services.financial_service import FinancialService
from ui.components import kpi
from ui.components.company_selector import render_company_selector
from ui.components.financial_table import render_financial_table
from ui.utils.formatting import (
    format_cnpj,
    format_currency,
    format_multiple,
    format_percent,
)
from ui.utils.session import init_session_state, set_selected_ticker


def millions(value):
    """Short enough for a card: R$ mi below one billion, R$ bi above."""
    if value is not None and abs(value) >= 1e9:
        return format_currency(value / 1e9, decimals=1, scale_label="bi")
    return format_currency(value / 1_000_000.0 if value is not None else None, decimals=1, scale_label="mi")


def change(value):
    """Variação anual como texto com sinal (a seta do cartão segue o sinal)."""
    return format_percent(value, is_fraction=True) if value is not None else None


def render_company_page() -> None:
    """Render single company profile and headline fundamentals view."""
    init_session_state()

    st.title("Empresa")

    active_tk, _ = render_company_selector(
        key="company_page_selector",
        label="Buscar por ticker, razão social ou CNPJ",
    )

    company_svc = CompanyService()
    header = company_svc.get_company_header(active_tk)

    if not header:
        st.warning(f"Empresa '{active_tk}' não encontrada no catálogo.")
        return

    status = header.get("status", "ATIVO")
    tickers_list = ", ".join(header.get("tickers", [])) or active_tk
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(header.get("corporate_name", "N/D"))
            st.badge(status.capitalize(), color="green" if status == "ATIVO" else "red",
                     icon=":material/check_circle:" if status == "ATIVO" else ":material/block:")
        st.markdown(
            f"**Nome de pregão:** {header.get('trade_name', 'N/D')} · **Tickers B3:** {tickers_list}  \n"
            f"**CNPJ:** {format_cnpj(header.get('cnpj'))} · **Código CVM:** {header.get('cd_cvm', 'N/D')} · **Setor:** {header.get('sector', 'N/D')}"
        )

    metrics = company_svc.get_key_metrics_summary(active_tk)
    ref_year = metrics.get("year", "último exercício")
    st.subheader(f"Indicadores do exercício {ref_year}")
    st.caption(
        f"Regime: {'consolidado' if metrics.get('consolidated') else 'individual'} · entrega CVM: {metrics.get('filing_date') or 'não disponível'} · "
        "última versão anual disponível. ROE usa o patrimônio de encerramento. EBITDA e múltiplos sem insumos suficientes aparecem como N/D."
    )
    roe, roe_delta = metrics.get("roe"), metrics.get("roe_delta_pp")
    kpi.metric_row([
        dict(label="Receita de intermediação" if metrics.get("financial_profile") == "financial_institution" else "Receita líquida",
             value=millions(metrics.get("net_revenue")), delta=change(metrics.get("net_revenue_yoy")), help="Variação: contra o ano anterior"),
        dict(label="EBITDA", value=millions(metrics.get("ebitda")), delta=change(metrics.get("ebitda_yoy")), help="Variação: contra o ano anterior"),
        dict(label="Lucro líquido", value=millions(metrics.get("net_income")), delta=change(metrics.get("net_income_yoy")),
             help="Lucro líquido total (conta 3.11). Variação: contra o ano anterior"),
        dict(label="ROE", value=format_percent(roe, is_fraction=True, show_sign=False) if roe is not None else "N/D",
             delta=f"{roe_delta:+.1f} p.p.".replace(".", ",", 1) if roe_delta is not None else None, help="Retorno sobre o patrimônio"),
        dict(label="Alavancagem", value=format_multiple(metrics.get("net_debt_ebitda"), decimals=2), help="Dívida líquida / EBITDA"),
    ])

    with st.container(horizontal=True):
        if st.button("Ver demonstrações detalhadas", type="primary", icon=":material/receipt_long:"):
            set_selected_ticker(active_tk)
            st.switch_page("app_pages/3_demonstracoes.py")
        if st.button("Ver cotações", icon=":material/candlestick_chart:"):
            set_selected_ticker(active_tk)
            st.switch_page("app_pages/4_cotacoes.py")

    statement = st.segmented_control("Demonstração sintética", ["DRE", "BPA"], default="DRE", required=True, key="company_statement",
                                     format_func={"DRE": "Resultado (DRE)", "BPA": "Balanço patrimonial (ativo)"}.get)
    matrix = FinancialService().get_statement_matrix(ticker=active_tk, statement_type=statement, frequency="annual", scale="millions")
    render_financial_table(matrix, show_export=False)


render_company_page()
