"""Database Health and Pipeline Update Page."""

import streamlit as st
from datetime import date

from marketdata.services.update_service import UpdateService
from marketdata.validation.financials import validate_balance_sheet_equation
from marketdata.validation.prices import validate_prices_dataframe
from ui.components.metric_card import render_metric_card
from ui.styles import apply_custom_styles
from ui.utils.formatting import format_brazilian_number
from ui.utils.session import init_session_state


def render_update_page() -> None:
    """Render database status and pipeline trigger controls."""
    init_session_state()
    apply_custom_styles()

    st.title("⚙️ Atualização e Saúde da Base")
    st.caption(
        "Monitore o catálogo DuckDB, audite a integridade dos dados e dispare atualizações incrementais."
    )

    update_svc = UpdateService()
    diag = update_svc.get_system_overview()
    if diag.get("errors"):
        st.warning(
            "Alguns conjuntos estão indisponíveis. As contagens abaixo podem estar incompletas; consulte os logs."
        )
    counts = diag.get("counts", {})
    storage = diag.get("storage", {})

    # 1. Diagnostic Summary Cards
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            title="Catálogo DuckDB",
            value=f"{format_brazilian_number(storage.get('database_size_mb', 0.0), decimals=1)} MB",
            subtitle="Tamanho em Disco",
        )
    with col2:
        render_metric_card(
            title="Demonstrações CVM",
            value=f"{format_brazilian_number(counts.get('financial_statements', 0), decimals=0)}",
            subtitle=f"De {counts.get('financials_min_date')} a {counts.get('financials_max_date')}",
        )
    with col3:
        render_metric_card(
            title="Séries de Cotações",
            value=f"{format_brazilian_number(counts.get('prices', 0), decimals=0)}",
            subtitle=f"De {counts.get('prices_min_date')} a {counts.get('prices_max_date')}",
        )
    with col4:
        raw_s = storage.get("raw", {}).get("size_mb", 0.0)
        render_metric_card(
            title="Armazenamento Bruto",
            value=f"{format_brazilian_number(raw_s, decimals=1)} MB",
            subtitle=f"{storage.get('raw', {}).get('count', 0)} arquivos zip/csv",
        )

    from marketdata.config import load_config

    cfg = load_config()
    manifest_path = cfg.storage.gold_dir.parent / "manifest.json"
    if manifest_path.exists():
        import json

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        st.caption(
            f"Geração: {manifest['generation']} • Conflitos de origem: {manifest.get('conflicting_filing_groups',0)} grupos"
        )
        if manifest.get("conflicting_filing_groups"):
            st.warning(
                "Há valores conflitantes nos arquivos oficiais. Demonstrativos correntes afetados são excluídos dos cálculos; originais permanecem na base."
            )
            with st.expander("Consultar conflitos de origem"):
                import polars as pl

                st.dataframe(
                    pl.read_parquet(
                        cfg.storage.silver_dir / "financial_conflicts.parquet"
                    )
                )
    st.markdown("---")

    # 2. Pipeline Execution Panel
    st.subheader("🔄 Executar Atualização Incremental")
    st.markdown(
        "Baixa arquivos mais recentes da CVM (DFP/ITR/FCA) e COTAHIST da B3, processando até as camadas analíticas."
    )

    col_u1, col_u2 = st.columns(2)
    with col_u1:
        start_year = st.number_input(
            "Ano Inicial:",
            min_value=2010,
            max_value=date.today().year,
            value=2023,
            step=1,
        )
    with col_u2:
        end_year = st.number_input(
            "Ano Final:",
            min_value=2010,
            max_value=date.today().year,
            value=2023,
            step=1,
        )

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        sample_only = st.checkbox(
            "Apenas cotações B3 da carteira de amostra (CVM mantém todas as companhias)",
            value=True,
        )
    with col_c2:
        force = st.checkbox("Forçar re-download e reprocessamento", value=False)

    if st.button(
        "🚀 Iniciar Atualização do Pipeline", type="primary", use_container_width=True
    ):
        status_container = st.empty()
        progress_bar = st.progress(10)

        def log_step(msg: str):
            status_container.info(f"⏳ {msg}")

        with st.spinner("Executando pipeline incremental..."):
            progress_bar.progress(30)
            result = update_svc.run_incremental_update(
                start_year=int(start_year),
                end_year=int(end_year),
                sample_only=sample_only,
                force=force,
                progress_callback=log_step,
            )
            progress_bar.progress(100)

        if result.get("success"):
            st.success(
                f"✅ {result.get('message')} (Tempo: {result.get('elapsed_seconds', 0):.1f}s)"
            )
            st.cache_data.clear()
            st.rerun()
        else:
            st.error(f"❌ Erro na execução da atualização: {result.get('error')}")

    st.markdown("---")

    # 3. Data Integrity & Accounting Consistency Checks
    st.subheader("🧪 Auditoria e Sanidade dos Dados")
    st.markdown(
        "Verifica a equação patrimonial do balanço (Ativo = Passivo + PL) e sanidade das cotações."
    )

    if st.button("Executar Verificações de Consistência Contábil"):
        import polars as pl
        from marketdata.config import load_config

        cfg = load_config()

        col_v1, col_v2 = st.columns(2)

        # Fundamentals check
        with col_v1:
            st.markdown("##### Equação Patrimonial (Ativo = Passivo + PL)")
            fund_path = cfg.storage.gold_dir / "fundamentals.parquet"
            if fund_path.exists():
                df_fund = pl.read_parquet(fund_path)
                report = validate_balance_sheet_equation(df_fund)
                summ = report.summary()
                for k, v in summ.items():
                    st.write(f"- **{k}**: {v}")
                if summ.get("is_valid"):
                    st.success(
                        "Equação equilibrada nos períodos com insumos suficientes para verificação."
                    )
                else:
                    st.warning("Foram encontradas inconsistências contábeis.")
            else:
                st.info("Arquivo gold/fundamentals.parquet não encontrado.")

        # Prices check
        with col_v2:
            st.markdown("##### Sanidade de Cotações B3")
            prices_path = cfg.storage.silver_dir / "prices_daily.parquet"
            if prices_path.exists():
                df_prices = pl.read_parquet(prices_path)
                p_report = validate_prices_dataframe(df_prices)
                p_summ = p_report.summary()
                for k, v in p_summ.items():
                    st.write(f"- **{k}**: {v}")
                if p_summ.get("is_valid"):
                    st.success("Séries de preços validadas sem nulos ou anomalias.")
                else:
                    st.warning("Foram encontradas anomalias nos preços.")
            else:
                st.info("Arquivo silver/prices_daily.parquet não encontrado.")


render_update_page()
