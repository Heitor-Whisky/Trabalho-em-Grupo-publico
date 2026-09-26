"""External reference workflow; all reconciliation lives in the service."""
from datetime import date
import hashlib
import json
from pathlib import Path
import streamlit as st
from marketdata.services.reference_service import ReferenceService, frame
from marketdata.services.export_service import ExportService
from marketdata.config import load_config


def render_reference_page():
    st.title("Referência histórica e exportação de pesquisa")
    st.caption("Importe companhias, instrumentos e eventos. O diagnóstico não inicia downloads nem altera o cadastro.")
    path = st.text_input("Caminho do arquivo XLSX", key="reference_path")
    historical_path = st.text_input("Identificadores CVM históricos — JSON opcional", key="reference_historical_path")
    raw_manifest = st.text_input("Manifesto de arquivos locais — JSON opcional", key="reference_raw_manifest")
    treated = st.checkbox("Incluir camada contábil tratada e restrições")
    start = st.date_input("Data inicial da pesquisa", value=date(load_config().period.start_year, 1, 1))
    end = st.date_input("Data final da pesquisa", value=date.today())
    mode = st.selectbox("Versões das demonstrações", ["all", "latest", "as_of"],
                        format_func=lambda x: {"all": "Todas as versões armazenadas", "latest": "Última versão armazenada", "as_of": "Versão disponível no corte de conhecimento"}[x])
    cutoff = st.date_input("Data de conhecimento", value=date.today()) if mode == "as_of" else None
    if mode == 'as_of':
        st.caption('O corte usa a data de recebimento CVM disponível nos arquivos, até o fim do dia. Não há horário de divulgação nem reconstrução de versões ausentes.')
    fmt = st.selectbox("Formato da pesquisa", ["Parquet", "CSV internacional", "Excel"])
    from_raw = st.checkbox("Extrair dos ZIPs locais (inclui instrumentos fora da geração atual)")
    documents = st.multiselect('Documentos CVM', ['ITR','DFP'], default=['ITR','DFP'])
    service = ReferenceService()
    try:
        fingerprint = hashlib.sha256(Path(path).read_bytes()).hexdigest() if path and Path(path).is_file() else None
        historical_hash = hashlib.sha256(Path(historical_path).read_bytes()).hexdigest() if historical_path else None
        raw_hash = hashlib.sha256(Path(raw_manifest).read_bytes()).hexdigest() if raw_manifest else None
        signature = (path, (fingerprint, historical_hash, raw_hash, tuple(documents)), str(start), str(end), mode, str(cutoff), fmt, from_raw, treated,
                     str(service.md.config.storage.silver_dir))
        if st.button("Importar e executar dry run", disabled=not fingerprint or start > end):
            reference = service.load(path, historical_path=historical_path or None, raw_manifest_path=raw_manifest or None)
            st.session_state["reference_preview"] = (signature, reference, service.plan(reference, str(start), str(end), documents))
            st.session_state.pop("reference_export", None)
        preview = st.session_state.get("reference_preview")
        # Changing version/format retains the reconciliation, but invalidates any download.
        if preview and preview[0][:4] == signature[:4] and preview[0][-1] == signature[-1]:
            reference, plan = preview[1:]
            st.write({'Companhias selecionadas': plan['companies_selected'], 'Companhias reconciliadas': plan['companies_resolved'],
                      'Intervalos solicitados': plan['instrument_intervals'], 'Conflitos de instrumentos': plan['blocking_instrument_intervals']})
            with st.expander('Diagnóstico técnico completo'):
                st.json({k: v for k, v in plan.items() if k not in {'tasks', 'issues', 'company_diagnostics', 'instrument_diagnostics', 'event_link_diagnostics'}})
            with st.expander("Companhias e instrumentos reconciliados"):
                st.dataframe(frame(reference["Empresas"]), hide_index=True)
                st.dataframe(frame(reference["Tickers"]), hide_index=True)
                st.dataframe(frame(reference.get('Identificadores_CVM', [])), hide_index=True)
            with st.expander("Pendências e conflitos"):
                st.dataframe(frame(plan["issues"]), hide_index=True)
            with st.expander("Vínculos de eventos por ocorrência e revisão externa"):
                st.dataframe(frame(reference.get("Vinculos_Eventos", [])), hide_index=True)
                st.dataframe(frame(reference.get("Revisao", [])), hide_index=True)
                st.caption("Sem vínculo explícito, a ocorrência e a regra permanecem não verificadas. Cadastro não comprova cotações disponíveis.")
            with st.expander("Tarefas planejadas — nenhum download iniciado"):
                st.json(plan["tasks"])
            st.caption("A exportação consulta os dados locais nos intervalos reconciliados. Eventos são contexto de identidade; não emendam séries nem ajustam preços.")
            if st.button("Exportar dados locais da referência"):
                tables = service.export(reference, str(start), str(end), mode, str(cutoff) if cutoff else None, from_raw, treated=treated, document_types=documents)
                if fmt == "Excel":
                    payload, extension = ExportService.build_multisheet_excel(tables), "xlsx"
                else:
                    payload, extension = ExportService.build_table_files(tables, fmt)
                st.session_state["reference_export"] = (signature, payload, extension, {k:len(v) for k,v in tables.items()})
        result = st.session_state.get("reference_export")
        if result and result[0] == signature:
            st.write(result[3])
            st.download_button("Baixar pesquisa", result[1], file_name="pesquisa." + result[2], on_click="ignore")
    except (OSError, ValueError) as exc:
        st.error(str(exc))
    finally:
        service.md.close()


render_reference_page()
