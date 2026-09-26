"""Financial Statements Page: DRE, BPA, BPP, and DFC with matrix pivot, scales, and charts."""

import streamlit as st

from marketdata.services.financial_service import FinancialService
from ui.components.charts import render_statement_evolution_chart
from ui.components.company_selector import render_company_selector
from ui.components.financial_table import render_financial_table
from ui.styles import apply_custom_styles
from ui.utils.session import get_selected_ticker, init_session_state


def render_financials_page() -> None:
    """Render interactive financial statements view."""
    init_session_state()
    apply_custom_styles()

    st.title("📑 Demonstrações Financeiras (CVM)")
    st.caption(
        "Acesse dados contábeis padronizados das companhias abertas sem necessidade de SQL."
    )
    st.caption("Na DRE consolidada, 3.11 identifica o resultado total e 3.11.01 o atribuível aos controladores, quando informado. Trimestres standalone são valores derivados; contas originais e todas as versões estão em Extrair e exportar.")

    # 1. Company Selection
    col_sel, _ = st.columns([3, 2])
    with col_sel:
        active_tk, active_cia = render_company_selector(
            key="financials_company_selector",
            label="Empresa Selecionada:",
            show_details=False,
        )

    # 2. Statement Filters
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        stmt_options = {
            "DRE": "DRE (Demonstração do Resultado)",
            "BPA": "BPA (Balanço Patrimonial Ativo)",
            "BPP": "BPP (Balanço Patrimonial Passivo)",
            "DFC_MI": "DFC (Fluxo de Caixa Indireto)",
            "DFC_MD": "DFC (Fluxo de Caixa Direto)",
        }
        stmt_type = st.selectbox(
            "Tipo de Demonstrativo:",
            options=list(stmt_options.keys()),
            format_func=lambda k: stmt_options[k],
            index=0,
            key="stmt_type_selector",
        )

    with col2:
        freq_options = {
            "annual": "Anual (DFP)",
            "quarterly": "Trimestre standalone (inclui Q4)",
        }
        freq = st.selectbox(
            "Periodicidade:",
            options=list(freq_options.keys()),
            format_func=lambda k: freq_options[k],
            index=0,
            key="stmt_freq_selector",
        )

    with col3:
        scale_options = {
            "millions": "Milhões (R$ mi)",
            "thousands": "Milhares (R$ mil)",
            "billions": "Bilhões (R$ bi)",
            "units": "Unidades (R$)",
        }
        scale = st.selectbox(
            "Escala dos Valores:",
            options=list(scale_options.keys()),
            format_func=lambda k: scale_options[k],
            index=0,
            key="stmt_scale_selector",
        )

    with col4:
        account_search = st.text_input(
            "Filtrar Conta Contábil:",
            placeholder="Ex: Receita, 3.01, Custos",
            key="stmt_account_search",
        )

    st.markdown("---")

    regime = st.selectbox(
        "Regime contábil", ["Preferir consolidado", "Consolidado", "Individual"]
    )
    consolidated = {
        "Preferir consolidado": None,
        "Consolidado": True,
        "Individual": False,
    }[regime]
    use_asof = st.checkbox("Limitar à data de entrega CVM (histórico disponível)")
    asof = st.date_input("Informações entregues até") if use_asof else None
    if use_asof:
        st.caption(
            "O corte usa filing_date. Versões antigas ausentes dos arquivos não são reconstruídas; não certifica ausência de bias histórico."
        )
    # 3. Fetch Matrix from Service Layer
    fin_svc = FinancialService()
    with st.spinner("Carregando demonstrativo contábil..."):
        matrix = fin_svc.get_statement_matrix(
            ticker=active_tk,
            statement_type=stmt_type,
            frequency=freq,
            scale=scale,
            consolidated=consolidated,
            as_of_date=str(asof) if asof else None,
        )

    if matrix.get("is_empty"):
        st.warning(
            f"Não foram encontrados registros de {stmt_options[stmt_type]} ({freq_options[freq]}) "
            f"para {active_tk} na base de dados."
        )
        return

    st.caption(
        matrix["consolidation"]
        + " • Última versão dentro do corte selecionado. Valores por ação permanecem em R$/ação."
    )
    with st.expander("Origem dos valores e transformações"):
        lineage = matrix["lineage"]
        if account_search:
            lineage = lineage[
                lineage["account_code"].str.contains(account_search, regex=False)
                | lineage["account_name"].str.contains(
                    account_search, case=False, regex=False
                )
            ]
        st.dataframe(lineage, hide_index=True)
        st.download_button(
            "Baixar rastreabilidade (CSV)",
            lineage.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"lineage_{active_tk}_{stmt_type}.csv",
            on_click="ignore",
        )
    # 4. Render Table
    st.subheader(f"{stmt_options[stmt_type]} — {active_tk}")
    render_financial_table(
        matrix_result=matrix,
        show_export=True,
        account_search=account_search,
    )

    st.markdown("---")

    # 5. Account Evolution Chart
    st.subheader("📊 Evolução Temporal de Linha Contábil")
    df = matrix["data"]
    account_choices = [
        f"{r['account_code']} - {r['account_name']}" for _, r in df.iterrows()
    ]

    if account_choices:
        sel_choice = st.selectbox(
            "Selecione uma conta para visualizar o gráfico:",
            options=account_choices,
            index=0,
            key="chart_account_choice",
        )
        sel_code = sel_choice.split(" - ")[0]
        series = fin_svc.get_statement_series(
            ticker=active_tk,
            account_code=sel_code,
            statement_type=stmt_type,
            frequency=freq,
            scale=scale,
            matrix=matrix,
        )

        render_statement_evolution_chart(
            periods=series.get("dates", []),
            values=series.get("values", []),
            title=f"Evolução: {series.get('account_name')} ({active_tk})",
            y_label=series.get("scale_label", "R$ Milhões"),
            series_name=sel_code,
        )


render_financials_page()
