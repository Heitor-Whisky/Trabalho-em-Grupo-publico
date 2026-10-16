"""Source-first extraction; the same request/service as the CLI."""
from datetime import date
import json
from pathlib import Path
import streamlit as st
from marketdata.services.extraction_service import ExtractionRequest, ExtractionService, ExtractionBundle

st.title("Extrair e exportar dados")
st.caption("Fundamentos da CVM e cotações de fontes separadas. A análise financeira é opcional no menu lateral.")
mode = st.radio("Origem do resultado", ["Nova consulta", "Snapshot local"], horizontal=True, key="extract_mode")
bundle = None
if mode == "Snapshot local":
    path = st.text_input("Diretório do snapshot (contém manifest.json)", key="extract_snapshot_path")
    if st.button("Abrir dados locais", disabled=not path):
        st.session_state.pop("extract_local", None)
        try:
            st.session_state["extract_local"] = (path, ExtractionBundle.load(path))
        except Exception as exc:
            st.error(str(exc))
    cached = st.session_state.get("extract_local")
    if cached and cached[0] == path:
        bundle = cached[1]
else:
    product = st.radio("1. Dados", ["Fundamentos", "Cotações"], horizontal=True, key="extract_product")
    source = "cvm" if product == "Fundamentos" else st.selectbox("2. Fonte", ["B3", "Yahoo"], key="extract_source").lower()
    label = "Códigos CVM, separados por vírgula" if source == "cvm" else "Tickers B3, separados por vírgula" if source == "b3" else "Símbolos Yahoo explícitos, separados por vírgula (ex.: PETR4.SA)"
    ids = st.text_input(label, key=f"extract_ids_{source}")
    left, right = st.columns(2)
    start = left.date_input("Data inicial", date(date.today().year - 1, 1, 1), key="extract_start")
    end = right.date_input("Data final inclusiva", date.today(), key="extract_end")
    options = {}
    binding_text = "{}"
    if source == "cvm":
        st.caption("Período por DT_REFER. Todas as contas das demonstrações selecionadas, inclusive customizadas. Sem multiplicação por ticker.")
        st.caption("Valores reportados do ITR podem ser acumulados no ano. Esta extração não os converte em trimestres isolados nem TTM.")
        options["documents"] = st.multiselect("Documentos", ["itr", "dfp"], default=["itr", "dfp"], key="extract_documents")
        options["statements"] = st.multiselect("Demonstrações (vazio = todas)", ["BPA", "BPP", "DRE", "DRA", "DFC_MI", "DFC_MD", "DMPL", "DVA"], key="extract_statements")
        options["regime"] = st.selectbox("Regime", ["both", "consolidated", "individual", "consolidated_or_individual"], format_func={"both": "Consolidado e individual (identificados separadamente)", "consolidated": "Somente consolidado", "individual": "Somente individual", "consolidated_or_individual": "Consolidado; herdar individual quando ausente no período"}.get, key="extract_regime")
        if options['regime']=='consolidated_or_individual':
            st.caption('Hipótese explícita: ausência de consolidado localizado é tratada como ausência de controladas. O individual mantém seu escopo e a marca de herança; consulte scope_diagnostics e as limitações dos arquivos.')
        options["versions"] = st.selectbox("Versões", ["all", "latest", "as_of"], format_func={"all": "Todas as versões disponíveis", "latest": "Última versão disponível", "as_of": "Disponível até a data de recebimento"}.get, key="extract_versions")
        if options["versions"] == "as_of":
            options["as_of_date"] = st.date_input("Corte por recebimento (DT_RECEB)", key="extract_cut")
        st.info("Contas reportadas: DRE 3.11 = lucro/prejuízo consolidado total; 3.11.01 = atribuível aos controladores, quando divulgado. Consulte a descrição original. Trimestres, TTM e margens derivados ficam na análise opcional.")
    elif source == "yahoo":
        st.warning("Yahoo é uma fonte opcional via biblioteca independente. Close não equivale ao preço bruto B3. Adjusted Close é do provedor e fica nulo quando não retornado. Volume não é volume financeiro. Sem reparação, preenchimento ou novos ajustes.")
        with st.expander("Associação explícita opcional ao instrumento"):
            st.caption('JSON: {"PETR4.SA": {"instrument_id": "seu_identificador", "isin": "ISIN"}}. Associação fornecida pelo usuário, sem validação histórica automática.')
            binding_text = st.text_area("Associações", "{}", key="extract_bindings")
    else:
        options["market_types"] = [x.strip() for x in st.text_input("Códigos de mercado (vazio = todos)", "010", key="extract_markets").split(",") if x.strip()]
        options["bdi_codes"] = [x.strip() for x in st.text_input("BDI (vazio = todos)", key="extract_bdi").split(",") if x.strip()]
        st.caption("COTAHIST sem ajuste. Volume financeiro, quantidade e número de negócios permanecem distintos. Downloads anuais são reutilizados.")
    with st.expander("Armazenamento e rede"):
        workspace = st.text_input("Diretório de resultados", "data/extractions", key="extract_workspace")
        raw = st.text_area("Diretórios de arquivos brutos locais (um por linha)", "data/raw", key="extract_raw")
        offline = st.checkbox("Somente arquivos/cache locais", value=True, key="extract_offline")
        refresh = st.checkbox("Nova consulta Yahoo, preservando snapshots anteriores", key="extract_refresh", disabled=source != "yahoo")
    signature = json.dumps([source, ids, str(start), str(end), options, binding_text, workspace, raw, offline, refresh], default=str, sort_keys=True)
    cached = st.session_state.get("extract_result")
    if cached and cached[0] != signature:
        st.info("Parâmetros alterados. Execute novamente para habilitar a exportação desta seleção.")
    if st.button("3. Executar consulta", type="primary", disabled=not ids.strip()):
        st.session_state.pop("extract_result", None)
        try:
            req = ExtractionRequest(source=source, identifiers=ids.split(","), start=start, end=end,
                bindings=json.loads(binding_text), **options)
            with st.spinner("Consultando arquivos e preparando o snapshot…"):
                result = ExtractionService(workspace, [x.strip() for x in raw.splitlines() if x.strip()]).run(req, offline=offline, refresh=refresh)
            st.session_state["extract_result"] = (signature, result)
        except Exception as exc:
            st.error(f"Consulta não concluída: {exc}")
    cached = st.session_state.get("extract_result")
    if cached and cached[0] == signature:
        bundle = cached[1]
if bundle is not None:
    st.subheader("4. Resultado e cobertura")
    st.caption(f"Fonte: {bundle.manifest['query']['source'].upper()} · Snapshot: {bundle.path}")
    if bundle.manifest['query']['source'] == "yahoo":
        st.info("Produto do Yahoo: Close com tratamento do provedor; Adjusted Close inclui ajustes do provedor. Volume em ações/unidades. Eventos retornados não comprovam histórico completo. Nenhum ajuste adicional aplicado.")
        if 'price_quality_summary' in bundle.tables:
            st.caption("Qualidade por campo: falha objetiva, suspeita e ausência são distintas. Volume zero é permitido. Saltos não geram reparação; os valores originais são preservados.")
            st.dataframe(bundle.tables['price_quality_summary'],hide_index=True)
    st.dataframe(bundle.tables["coverage"], hide_index=True)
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
    with st.expander("Avisos, parâmetros e proveniência"):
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
        st.caption(f'{selected_table.height:,} contas na consulta. O pacote completo preserva todas as contas extraídas.')
    sample = selected_table.head(100)
    preferred = ["date", "provider_symbol", "ticker", "open", "high", "low", "close", "close_raw", "adjusted_close", "volume", "quantity", "trades_count", "reference_date", "cd_cvm", "statement_type", "consolidated", "account_code", "account_name", "value", "scale", "value_normalized", "filing_version", "filing_date", "event_type", "amount", "numerator", "denominator"]
    ordered = [c for c in preferred if c in sample.columns]
    st.dataframe(sample.select(ordered + [c for c in sample.columns if c not in ordered]), hide_index=True)
    if table == 'reported_fundamentals':
        from marketdata.services.analytical_export import export_bytes
        st.download_button('Exportar esta consulta reportada (Parquet)', export_bytes(selected_table),
            file_name='fundamentos_reportados_consulta.parquet', mime='application/octet-stream')
    format = st.selectbox("5. Formato de exportação", ["parquet", "csv", "xlsx"])
    try:
        st.download_button("Exportar tabelas e manifesto", bundle.export_bytes(format), file_name=f"{bundle.manifest['query']['source']}_{bundle.manifest['query_id'][:12]}.zip", mime="application/zip")
    except ValueError as exc:
        st.error(str(exc))
