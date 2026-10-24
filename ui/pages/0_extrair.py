"""Extrator de dados: fundamentos da CVM e cotações da B3 ou do Yahoo, pela mesma requisição e serviço da CLI (ExtractionService).

Nada é baixado antes de "Executar consulta" e, por padrão, só os arquivos locais são usados. Mudar um filtro invalida a exportação
até executar de novo. "Snapshot local" reabre uma extração anterior (pasta com manifest.json) sem rede, conferindo os hashes.
"""
from datetime import date
import json
import streamlit as st
from marketdata.services.extraction_service import ExtractionRequest, ExtractionService, ExtractionBundle
from ui.components.pickers import absolute, path_picker
from ui.utils import tables

st.title("Extrair e exportar")
st.caption("Fundamentos da CVM e cotações da B3 ou do Yahoo, de fontes separadas, com cobertura, manifesto e exportação em ZIP. "
           "As páginas de análise são opcionais.")
mode = st.radio("Origem do resultado", ["Nova consulta", "Snapshot local"], horizontal=True, key="extract_mode",
                help="Snapshot local reabre uma extração anterior sem acesso à rede.")
bundle = None
if mode == "Snapshot local":
    with st.container(border=True):
        st.subheader("Abrir um snapshot", icon=":material/folder_open:")
        path = path_picker("Snapshot do projeto", ["data/extractions/snapshots/*/*/manifest.json", "data/extractions/*/snapshots/*/*/manifest.json"],
                           key="extract_snapshot_pick", text_key="extract_snapshot_path", kind="dir", parent=True,
                           text_label="Diretório do snapshot (contém manifest.json)")
        path = str(absolute(path)) if path else path
        if st.button("Abrir dados locais", disabled=not path, type="primary", icon=":material/folder_open:"):
            st.session_state.pop("extract_local", None)
            try:
                st.session_state["extract_local"] = (path, ExtractionBundle.load(path))
            except Exception as exc:
                st.error(str(exc))
    cached = st.session_state.get("extract_local")
    if cached and cached[0] == path:
        bundle = cached[1]
else:
    with st.container(border=True):
        st.subheader("1. Dados e fonte", icon=":material/database:")
        left, right = st.columns(2)
        with left:
            product = st.radio("Dados", ["Fundamentos", "Cotações"], horizontal=True, key="extract_product")
        with right:
            source = "cvm" if product == "Fundamentos" else st.selectbox("Fonte", ["B3", "Yahoo"], key="extract_source").lower()
            if source == "cvm":
                st.caption("Fonte: dados abertos da CVM (ITR e DFP).")
    with st.container(border=True):
        st.subheader("2. Filtros", icon=":material/filter_alt:")
        label = "Códigos CVM, separados por vírgula" if source == "cvm" else "Tickers B3, separados por vírgula" if source == "b3" else "Símbolos Yahoo explícitos, separados por vírgula (ex.: PETR4.SA)"
        ids = st.text_input(label, key=f"extract_ids_{source}")
        left, right = st.columns(2)
        start = left.date_input("Data inicial", date(date.today().year - 1, 1, 1), key="extract_start", format="DD/MM/YYYY")
        end = right.date_input("Data final inclusiva", date.today(), key="extract_end", format="DD/MM/YYYY")
        options = {}
        binding_text = "{}"
        if source == "cvm":
            left, right = st.columns(2)
            options["documents"] = left.multiselect("Documentos", ["itr", "dfp"], default=["itr", "dfp"], key="extract_documents", format_func=str.upper)
            options["statements"] = right.multiselect("Demonstrações", ["BPA", "BPP", "DRE", "DRA", "DFC_MI", "DFC_MD", "DMPL", "DVA"], key="extract_statements",
                                                      placeholder="Todas as demonstrações")
            left, right = st.columns(2)
            options["regime"] = left.selectbox("Regime", ["both", "consolidated", "individual", "consolidated_or_individual"], format_func={"both": "Consolidado e individual (identificados separadamente)", "consolidated": "Somente consolidado", "individual": "Somente individual", "consolidated_or_individual": "Consolidado; herdar individual quando ausente no período"}.get, key="extract_regime")
            options["versions"] = right.selectbox("Versões", ["all", "latest", "as_of"], format_func={"all": "Todas as versões disponíveis", "latest": "Última versão disponível", "as_of": "Disponível até a data de recebimento"}.get, key="extract_versions")
            if options['regime'] == 'consolidated_or_individual':
                st.caption('Hipótese explícita: ausência de consolidado localizado é tratada como ausência de controladas. O individual mantém seu escopo e a marca de herança; consulte scope_diagnostics e as limitações dos arquivos.')
            if options["versions"] == "as_of":
                options["as_of_date"] = st.date_input("Corte por recebimento (DT_RECEB)", key="extract_cut", format="DD/MM/YYYY")
            with st.expander("Notas sobre a fonte", icon=":material/info:"):
                st.markdown("- Período por DT_REFER. Todas as contas das demonstrações selecionadas, inclusive customizadas. Sem multiplicação por ticker.\n"
                            "- Valores reportados do ITR podem ser acumulados no ano. Esta extração não os converte em trimestres isolados nem TTM.")
            st.info("Contas reportadas: DRE 3.11 = lucro/prejuízo consolidado total; 3.11.01 = atribuível aos controladores, quando divulgado. Consulte a descrição original. Trimestres, TTM e margens derivados ficam na análise opcional.",
                    icon=":material/receipt_long:")
        elif source == "yahoo":
            st.warning("Yahoo é uma fonte opcional via biblioteca independente. Close não equivale ao preço bruto B3. Adjusted Close é do provedor e fica nulo quando não retornado. Volume não é volume financeiro. Sem reparação, preenchimento ou novos ajustes.")
            with st.expander("Associação explícita opcional ao instrumento", icon=":material/link:"):
                st.caption('JSON: {"PETR4.SA": {"instrument_id": "seu_identificador", "isin": "ISIN"}}. Associação fornecida pelo usuário, sem validação histórica automática.')
                binding_text = st.text_area("Associações", "{}", key="extract_bindings")
        else:
            left, right = st.columns(2)
            options["market_types"] = [x.strip() for x in left.text_input("Códigos de mercado (vazio = todos)", "010", key="extract_markets").split(",") if x.strip()]
            options["bdi_codes"] = [x.strip() for x in right.text_input("BDI (vazio = todos)", key="extract_bdi").split(",") if x.strip()]
            st.caption("COTAHIST sem ajuste. Volume financeiro, quantidade e número de negócios permanecem distintos. Downloads anuais são reutilizados.")
        with st.expander("Armazenamento e rede", icon=":material/storage:"):
            workspace = st.text_input("Diretório de resultados", "data/extractions", key="extract_workspace")
            raw = st.text_area("Diretórios de arquivos brutos locais (um por linha)", "data/raw", key="extract_raw")
            offline = st.checkbox("Somente arquivos/cache locais", value=True, key="extract_offline",
                                  help="Desmarque para autorizar o download dos arquivos que faltarem. Nada é baixado antes de Executar consulta.")
            refresh = st.checkbox("Nova consulta Yahoo, preservando snapshots anteriores", key="extract_refresh", disabled=source != "yahoo")
        st.caption("Rede: " + ("só arquivos locais (nenhum download)." if offline else "download autorizado para os arquivos que faltarem."))
    signature = json.dumps([source, ids, str(start), str(end), options, binding_text, workspace, raw, offline, refresh], default=str, sort_keys=True)
    cached = st.session_state.get("extract_result")
    if cached and cached[0] != signature:
        st.info("Parâmetros alterados. Execute novamente para habilitar a exportação desta seleção.", icon=":material/refresh:")
    if st.button("3. Executar consulta", type="primary", disabled=not ids.strip(), icon=":material/play_arrow:"):
        st.session_state.pop("extract_result", None)
        try:
            req = ExtractionRequest(source=source, identifiers=ids.split(","), start=start, end=end,
                bindings=json.loads(binding_text), **options)
            with st.status("Consultando arquivos e preparando o snapshot…", expanded=False) as progress:
                result = ExtractionService(workspace, [x.strip() for x in raw.splitlines() if x.strip()]).run(req, offline=offline, refresh=refresh)
                progress.update(label="Consulta concluída", state="complete")
            st.session_state["extract_result"] = (signature, result)
        except Exception as exc:
            st.error(f"Consulta não concluída: {exc}")
    cached = st.session_state.get("extract_result")
    if cached and cached[0] == signature:
        bundle = cached[1]
if bundle is not None:
    st.subheader("4. Resultado e cobertura", icon=":material/fact_check:")
    st.caption(f"Fonte: {bundle.manifest['query']['source'].upper()} · Snapshot: {bundle.path}")
    if bundle.manifest['query']['source'] == "yahoo":
        st.info("Produto do Yahoo: Close com tratamento do provedor; Adjusted Close inclui ajustes do provedor. Volume em ações/unidades. Eventos retornados não comprovam histórico completo. Nenhum ajuste adicional aplicado.")
        if 'price_quality_summary' in bundle.tables:
            st.caption("Qualidade por campo: falha objetiva, suspeita e ausência são distintas. Volume zero é permitido. Saltos não geram reparação; os valores originais são preservados.")
            tables.show(bundle.tables['price_quality_summary'], alt="Resumo de qualidade das cotações do Yahoo")
    tables.show(bundle.tables["coverage"], alt="Cobertura da consulta por identificador")
    messages = {
        "invalid_source_file": "Pacote CVM inválido: confira membros, esquema, tipo/ano e integridade nos detalhes. Isso não significa ausência de documentos da empresa.",
        "content_partial": "Conteúdo CVM parcial: somente membros utilizáveis foram processados. Consulte as limitações e os membros rejeitados no manifesto.",
        "source_unavailable_or_failed": "Arquivo local ausente ou falha no processamento/download. Veja os detalhes abaixo; isso não significa ausência de negociação.",
        "records_observed_source_gaps": "Há registros, mas faltam arquivos ou houve falha em parte da consulta.",
        "processed_without_matching_records": "Arquivos processados sem registros correspondentes aos filtros.",
        "provider_symbol_not_found": "Símbolo não encontrado pelo Yahoo. Não houve substituição por sucessora ou outra classe.",
        "no_price_history_returned": "O Yahoo não retornou histórico de preços para a janela. Símbolos antigos podem não estar disponíveis.",
        "access_failed": "Falha de acesso/rede ao Yahoo após tentativas limitadas. Consulte error_type; tente novamente mais tarde.",
        "provider_query_rejected": "O Yahoo rejeitou a consulta; confira símbolo e datas.",
        "optional_dependency_unavailable": "Instale a dependência opcional no mesmo ambiente da interface: python -m pip install -e .[yahoo]",
        "missing_locally_download_not_requested": "Não há snapshot válido desta consulta. Desmarque Somente arquivos/cache locais para autorizar o download.",
        "no_records_returned": "A fonte retornou uma resposta sem registros para esta janela.",
    }
    for status in bundle.tables["coverage"]["status"].unique().to_list():
        if status in messages:
            st.warning(messages[status])
    if "boundary_gap" in bundle.tables["coverage"].columns and bundle.tables["coverage"]["boundary_gap"].any():
        st.warning("Histórico observado não alcança as bordas da consulta (diferença superior a sete dias). Cobertura parcial possível; não houve preenchimento.")
    st.caption("Registros observados não certificam cobertura histórica completa. Ausência de registro não significa volume zero.")
    with st.expander("Avisos, parâmetros e proveniência (manifesto)", icon=":material/data_object:"):
        st.json(bundle.manifest)
    names = [k for k in bundle.tables if k != "coverage"]
    table = st.selectbox("Amostra da tabela", names, format_func=lambda name: {"prices": "Cotações", "events": "Eventos retornados", "statements": "Contas reportadas",'price_diagnostics':'Diagnósticos por registro e campo','price_quality_summary':'Resumo de qualidade'}.get(name, name))
    selected_table = bundle.tables[table]
    if table == 'reported_fundamentals':
        st.info('Fundamentos reportados: períodos originais, sem reconstrução de trimestre ou TTM. Etiquetas de D&A e dívida são candidatos; não autorizam soma ou uso analítico sem validação de abrangência.')
        from marketdata.services.reported_fundamentals import ReportedFundamentals
        catalog = ReportedFundamentals().catalog['concepts']
        labels = {r['concept']: r['label'] for r in catalog}
        concepts = st.multiselect('Conceitos prioritários (vazio = todas as contas)', list(labels), format_func=labels.get)
        if concepts:
            selected_table = ReportedFundamentals().query(selected_table, concepts=concepts)
        st.caption(f'{selected_table.height:,} contas na consulta. O pacote completo preserva todas as contas extraídas.'.replace(",", "."))
    sample = selected_table.head(100)
    preferred = ["date", "provider_symbol", "ticker", "open", "high", "low", "close", "close_raw", "adjusted_close", "volume", "quantity", "trades_count", "reference_date", "cd_cvm", "statement_type", "consolidated", "account_code", "account_name", "value", "scale", "value_normalized", "filing_version", "filing_date", "event_type", "amount", "numerator", "denominator"]
    ordered = [c for c in preferred if c in sample.columns]
    st.dataframe(sample.select(ordered + [c for c in sample.columns if c not in ordered]), hide_index=True)
    st.caption("Prévia de até 100 linhas; a exportação contém todas.")
    if table == 'reported_fundamentals':
        from marketdata.services.analytical_export import export_bytes
        st.download_button('Baixar esta consulta reportada (Parquet)', export_bytes(selected_table),
            file_name='fundamentos_reportados_consulta.parquet', mime='application/octet-stream', icon=":material/download:")
    with st.container(border=True):
        st.subheader("5. Exportação", icon=":material/archive:")
        format = st.segmented_control("Formato das tabelas", ["parquet", "csv", "xlsx"], default="parquet", required=True, key="extract_format",
                                      format_func={"parquet": "Parquet", "csv": "CSV", "xlsx": "Excel"}.get)
        st.caption("ZIP com uma tabela por arquivo e o manifesto. O Excel não é truncado: acima de 1.048.575 linhas por tabela, escolha Parquet ou CSV.")
        try:
            st.download_button("Baixar tabelas e manifesto (ZIP)", bundle.export_bytes(format), file_name=f"{bundle.manifest['query']['source']}_{bundle.manifest['query_id'][:12]}.zip",
                               mime="application/zip", type="primary", icon=":material/download:")
        except ValueError as exc:
            st.error(str(exc))
