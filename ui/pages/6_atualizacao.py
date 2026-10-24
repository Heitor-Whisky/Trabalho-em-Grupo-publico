"""Atualização da geração local: situação do catálogo DuckDB, atualização incremental em segundo plano e verificações de consistência."""

import streamlit as st
from datetime import date

from ui.components import kpi, status
from ui.utils import local_data, tables
from ui.utils.formatting import format_brazilian_number
from ui.utils.session import init_session_state


def render_update_page() -> None:
    """Render database status and pipeline trigger controls."""
    init_session_state()

    st.title("Atualização da geração local")
    st.caption(
        "Situação do catálogo DuckDB da geração local, atualização incremental a partir da CVM e da B3 e verificações de consistência."
    )

    diag = local_data.overview(local_data.generation_stamp())
    if diag.get("errors"):
        st.warning(
            "Alguns conjuntos estão indisponíveis. As contagens abaixo podem estar incompletas; consulte os logs."
        )
    counts = diag.get("counts", {})
    storage = diag.get("storage", {})

    kpi.metric_row([
        dict(label="Catálogo DuckDB", value=f"{format_brazilian_number(storage.get('database_size_mb', 0.0), decimals=1)} MB", help="Tamanho em disco"),
        dict(label="Demonstrações CVM", value=format_brazilian_number(counts.get("financial_statements", 0), decimals=0),
             help=f"De {counts.get('financials_min_date')} a {counts.get('financials_max_date')}"),
        dict(label="Cotações", value=format_brazilian_number(counts.get("prices", 0), decimals=0),
             help=f"De {counts.get('prices_min_date')} a {counts.get('prices_max_date')}"),
        dict(label="Arquivos brutos", value=f"{format_brazilian_number(storage.get('raw', {}).get('size_mb', 0.0), decimals=1)} MB",
             help=f"{storage.get('raw', {}).get('count', 0)} arquivos zip/csv"),
    ])

    manifest = local_data.manifest()
    if manifest:
        st.caption(f"Geração: {manifest['generation']} · conflitos de origem: {manifest.get('conflicting_filing_groups', 0)} grupos")
        if manifest.get("conflicting_filing_groups"):
            st.warning(
                "Há valores conflitantes nos arquivos oficiais. Demonstrativos correntes afetados são excluídos dos cálculos; originais permanecem na base."
            )
            box = st.expander("Consultar conflitos de origem", icon=":material/rule:", key="update_conflicts_open", on_change="rerun")
            with box:
                if box.open:  # read only when the panel is open
                    frame = local_data.conflicts()
                    if frame is not None:
                        tables.show(frame, alt="Conflitos de origem nos arquivos oficiais")

    with st.container(border=True):
        st.subheader("Atualização incremental", icon=":material/sync:")
        st.caption("Baixa os arquivos mais recentes da CVM (DFP, ITR e FCA) e a COTAHIST da B3 e refaz as camadas analíticas.")

        from marketdata.config import load_config

        update_cfg = load_config()  # default years from config.yaml (period), not fixed
        with st.form("update_form", border=False):
            col_u1, col_u2 = st.columns(2)
            start_year = col_u1.number_input(
                "Ano inicial", min_value=2010, max_value=date.today().year, value=min(update_cfg.period.start_year, date.today().year), step=1,
            )
            end_year = col_u2.number_input(
                "Ano final", min_value=2010, max_value=date.today().year, value=min(update_cfg.period.end_year, date.today().year), step=1,
            )
            sample_only = st.checkbox("Só cotações B3 da carteira de amostra (a CVM mantém todas as empresas)", value=True)
            force = st.checkbox("Forçar novo download e reprocessamento", value=False)
            st.caption("A atualização roda em segundo plano: a tela continua livre e o log aparece abaixo e em Pesquisa › Tarefas em segundo plano.")
            submitted = st.form_submit_button("Iniciar atualização", type="primary", icon=":material/play_arrow:")
        if submitted:
            from marketdata.services.job_runner import research_command

            argv = ["update", "--start-year", str(int(start_year)), "--end-year", str(int(end_year))]
            argv += ["--sample-only"] if sample_only else []
            argv += ["--force"] if force else []
            status.launch(f"Atualização {int(start_year)}–{int(end_year)}", research_command(*argv), key="update_job")
        status.job_status("update_job")

    with st.container(border=True):
        st.subheader("Verificações de consistência", icon=":material/fact_check:")
        st.caption("Confere a equação patrimonial (ativo = passivo + PL) e a sanidade das cotações da geração atual. "
                   "O resultado fica guardado até a geração mudar.")
        if st.button("Executar verificações", key="update_checks") or st.session_state.get("update_checks_done"):
            st.session_state["update_checks_done"] = True
            checks = local_data.file_checks()
            col_v1, col_v2 = st.columns(2)
            with col_v1:
                st.markdown("**Equação patrimonial**")
                summary = checks["balance"]
                if summary is None:
                    st.info("Arquivo gold/fundamentals.parquet não encontrado.")
                else:
                    tables.kv(summary)
                    if summary.get("is_valid"):
                        st.success("Equação equilibrada nos períodos com insumos suficientes para verificação.")
                    else:
                        st.warning("Foram encontradas inconsistências contábeis.")
            with col_v2:
                st.markdown("**Cotações da B3**")
                summary = checks["prices"]
                if summary is None:
                    st.info("Arquivo silver/prices_daily.parquet não encontrado.")
                else:
                    tables.kv(summary)
                    if summary.get("is_valid"):
                        st.success("Séries de preços validadas sem nulos ou anomalias.")
                    else:
                        st.warning("Foram encontradas anomalias nos preços.")


render_update_page()
