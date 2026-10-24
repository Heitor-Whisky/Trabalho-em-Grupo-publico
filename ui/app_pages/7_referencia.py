"""Referência externa (planilha de empresas, instrumentos e eventos): diagnóstico sem downloads e exportação dos dados locais.
Toda a reconciliação fica no serviço (marketdata.services.reference_service), o mesmo da CLI."""
from datetime import date
import streamlit as st
from marketdata.services.reference_service import ReferenceService, frame
from marketdata.services.export_service import ExportService
from marketdata.config import load_config
from ui.components.pickers import absolute, path_picker
from ui.utils import tables as ui_tables
from ui.utils.delivery import file_sha256


def digest(text):
    """SHA-256 of the file named by `text` (cached by path, modification time and size); None when the file does not exist."""
    path = absolute(text)
    return file_sha256(path) if path is not None and path.is_file() else None


def render_reference_page():
    st.title("Referência externa")
    st.caption("Importe empresas, instrumentos e eventos de uma planilha de referência. O diagnóstico não inicia downloads nem altera o cadastro.")
    with st.container(border=True):
        st.subheader("Planilha e período", icon=":material/menu_book:")
        path = path_picker("Planilha de referência (XLSX)", ["Base_Referencia*.xlsx", "data/reference/*.xlsx"], key="reference_pick",
                           text_key="reference_path", text_label="Caminho do arquivo XLSX")
        path = str(absolute(path)) if path else path
        with st.expander("Arquivos opcionais", icon=":material/attach_file:"):
            historical_path = st.text_input("Identificadores CVM históricos (JSON)", key="reference_historical_path")
            raw_manifest = st.text_input("Manifesto de arquivos locais (JSON)", key="reference_raw_manifest")
        left, right = st.columns(2)
        start = left.date_input("Data inicial da pesquisa", value=date(load_config().period.start_year, 1, 1), format="DD/MM/YYYY")
        end = right.date_input("Data final da pesquisa", value=date.today(), format="DD/MM/YYYY")
        left, right = st.columns(2)
        mode = left.selectbox("Versões das demonstrações", ["all", "latest", "as_of"],
                              format_func=lambda x: {"all": "Todas as versões armazenadas", "latest": "Última versão armazenada", "as_of": "Versão disponível no corte de conhecimento"}[x])
        cutoff = right.date_input("Data de conhecimento", value=date.today(), format="DD/MM/YYYY") if mode == "as_of" else None
        if mode == 'as_of':
            st.caption('O corte usa a data de recebimento CVM disponível nos arquivos, até o fim do dia. Não há horário de divulgação nem reconstrução de versões ausentes.')
        left, right = st.columns(2)
        fmt = left.selectbox("Formato da pesquisa", ["Parquet", "CSV internacional", "Excel"])
        documents = right.multiselect('Documentos CVM', ['ITR', 'DFP'], default=['ITR', 'DFP'])
        treated = st.checkbox("Incluir camada contábil tratada e restrições")
        from_raw = st.checkbox("Extrair dos ZIPs locais (inclui instrumentos fora da geração atual)")
    service = ReferenceService()
    try:
        fingerprint = digest(path)
        historical_hash = digest(historical_path) if historical_path else None
        raw_hash = digest(raw_manifest) if raw_manifest else None
        if historical_path and historical_hash is None:
            raise OSError(f"Arquivo não encontrado: {historical_path}")
        if raw_manifest and raw_hash is None:
            raise OSError(f"Arquivo não encontrado: {raw_manifest}")
        signature = (path, (fingerprint, historical_hash, raw_hash, tuple(documents)), str(start), str(end), mode, str(cutoff), fmt, from_raw, treated,
                     str(service.md.config.storage.silver_dir))
        if st.button("Importar e executar dry run", disabled=not fingerprint or start > end, type="primary", icon=":material/fact_check:"):
            reference = service.load(path, historical_path=historical_path or None, raw_manifest_path=raw_manifest or None)
            st.session_state["reference_preview"] = (signature, reference, service.plan(reference, str(start), str(end), documents))
            st.session_state.pop("reference_export", None)
        preview = st.session_state.get("reference_preview")
        # Changing version/format retains the reconciliation, but invalidates any download.
        if preview and preview[0][:4] == signature[:4] and preview[0][-1] == signature[-1]:
            reference, plan = preview[1:]
            ui_tables.kv({'Empresas selecionadas': plan['companies_selected'], 'Empresas reconciliadas': plan['companies_resolved'],
                       'Intervalos solicitados': plan['instrument_intervals'], 'Conflitos de instrumentos': plan['blocking_instrument_intervals']})
            with st.expander('Diagnóstico técnico completo'):
                st.json({k: v for k, v in plan.items() if k not in {'tasks', 'issues', 'company_diagnostics', 'instrument_diagnostics', 'event_link_diagnostics'}})
            with st.expander("Empresas e instrumentos reconciliados"):
                st.dataframe(frame(reference["Empresas"]), hide_index=True)
                st.dataframe(frame(reference["Tickers"]), hide_index=True)
                st.dataframe(frame(reference.get('Identificadores_CVM', [])), hide_index=True)
            with st.expander("Pendências e conflitos"):
                st.dataframe(frame(plan["issues"]), hide_index=True)
            with st.expander("Vínculos de eventos por ocorrência e revisão externa"):
                st.dataframe(frame(reference.get("Vinculos_Eventos", [])), hide_index=True)
                st.dataframe(frame(reference.get("Revisao", [])), hide_index=True)
                st.caption("Sem vínculo explícito, a ocorrência e a regra permanecem não verificadas. Cadastro não comprova cotações disponíveis.")
            with st.expander("Tarefas planejadas (nenhum download iniciado)"):
                st.json(plan["tasks"])
            st.caption("A exportação consulta os dados locais nos intervalos reconciliados. Eventos são contexto de identidade; não emendam séries nem ajustam preços.")
            if st.button("Exportar dados locais da referência", icon=":material/output:"):
                tables = service.export(reference, str(start), str(end), mode, str(cutoff) if cutoff else None, from_raw, treated=treated, document_types=documents)
                if fmt == "Excel":
                    payload, extension = ExportService.build_multisheet_excel(tables), "xlsx"
                else:
                    payload, extension = ExportService.build_table_files(tables, fmt)
                st.session_state["reference_export"] = (signature, payload, extension, {k:len(v) for k,v in tables.items()})
        result = st.session_state.get("reference_export")
        if result and result[0] == signature:
            ui_tables.kv(result[3], key_label="Tabela", value_label="Linhas")
            st.download_button("Baixar pesquisa", result[1], file_name="pesquisa." + result[2], on_click="ignore", type="primary", icon=":material/download:")
    except (OSError, ValueError) as exc:
        st.error(str(exc))
    finally:
        service.md.close()


render_reference_page()
