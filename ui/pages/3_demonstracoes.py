"""Demonstrações contábeis da geração local: DRE, balanço e fluxo de caixa por período, com escala, rastreabilidade e gráfico."""

import streamlit as st

from marketdata.services.financial_service import FinancialService
from ui.components.charts import render_statement_evolution_chart
from ui.components.company_selector import render_company_selector
from ui.components.financial_table import render_financial_table
from ui.utils.session import init_session_state


def render_financials_page() -> None:
    """Render interactive financial statements view."""
    init_session_state()

    st.title("Demonstrações contábeis")
    st.caption(
        "Dados contábeis padronizados das empresas abertas da geração local. Na DRE consolidada, 3.11 identifica o resultado total e 3.11.01 "
        "o atribuível aos controladores, quando informado. Trimestres isolados são valores derivados; contas originais e todas as versões estão em Extrair e exportar."
    )

    filters = st.container(border=True)
    with filters:
        active_tk, active_cia = render_company_selector(
            key="financials_company_selector",
            label="Empresa",
            show_details=False,
        )
        col1, col2, col4 = st.columns(3)

    with col1:
        stmt_options = {
            "DRE": "DRE (demonstração do resultado)",
            "BPA": "BPA (balanço patrimonial: ativo)",
            "BPP": "BPP (balanço patrimonial: passivo e PL)",
            "DFC_MI": "DFC (fluxo de caixa, método indireto)",
            "DFC_MD": "DFC (fluxo de caixa, método direto)",
        }
        stmt_type = st.selectbox(
            "Demonstração",
            options=list(stmt_options.keys()),
            format_func=lambda k: stmt_options[k],
            index=0,
            key="stmt_type_selector",
        )

    with col2:
        freq_options = {
            "annual": "Anual (DFP)",
            "quarterly": "Trimestre isolado (inclui Q4)",
        }
        freq = st.selectbox(
            "Periodicidade",
            options=list(freq_options.keys()),
            format_func=lambda k: freq_options[k],
            index=0,
            key="stmt_freq_selector",
        )


    with col4:
        account_search = st.text_input(
            "Filtrar conta",
            placeholder="Ex: Receita, 3.01, Custos",
            key="stmt_account_search",
        )

    with filters:
        scale_options = {
            "thousands": "R$ mil",
            "millions": "R$ mi",
            "billions": "R$ bi",
            "units": "R$",
        }
        left, right = st.columns(2)
        with left:
            scale = st.segmented_control(
                "Escala dos valores",
                options=list(scale_options.keys()),
                format_func=lambda k: scale_options[k],
                default="millions",
                required=True,
                key="stmt_scale_selector",
            )
        regime = right.selectbox(
            "Regime contábil", ["Preferir consolidado", "Consolidado", "Individual"], key="stmt_regime"
        )
    consolidated = {
        "Preferir consolidado": None,
        "Consolidado": True,
        "Individual": False,
    }[regime]
    with filters:
        use_asof = st.toggle("Limitar à data de entrega CVM (histórico disponível)", key="stmt_use_asof")
        asof = st.date_input("Informações entregues até", format="DD/MM/YYYY", key="stmt_asof") if use_asof else None
        if use_asof:
            st.caption(
                "O corte usa filing_date. Versões antigas ausentes dos arquivos não são reconstruídas; não certifica ausência de bias histórico."
            )
    # 3. Fetch Matrix from Service Layer
    fin_svc = FinancialService()
    with st.spinner("Carregando a demonstração…"):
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
        + " · última versão dentro do corte selecionado. Valores por ação permanecem em R$/ação."
    )
    with st.expander("Origem dos valores e transformações", icon=":material/account_tree:"):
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
            lambda: lineage.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"lineage_{active_tk}_{stmt_type}.csv",
            on_click="ignore",
        )
    # 4. Render Table
    st.subheader(f"{stmt_options[stmt_type]} · {active_tk}")
    render_financial_table(
        matrix_result=matrix,
        show_export=True,
        account_search=account_search,
    )

    # 5. Account Evolution Chart
    st.subheader("Evolução de uma conta", icon=":material/bar_chart:")
    df = matrix["data"]
    account_choices = [
        f"{r['account_code']} - {r['account_name']}" for _, r in df.iterrows()
    ]

    if account_choices:
        sel_choice = st.selectbox(
            "Conta",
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
            title=f"{series.get('account_name')} ({active_tk})",
            y_label=series.get("scale_label", "R$ Milhões"),
            series_name=sel_code,
        )


render_financials_page()
