"""Export datasets with explicit filters and results preserved across reruns."""

from datetime import date
import json
import pandas as pd
import polars as pl
from marketdata.analytics.price_adjustments import BASES
import streamlit as st
from marketdata.services.export_service import ExportService
from marketdata.config import load_config
from ui.styles import apply_custom_styles
from ui.utils.session import init_session_state


def render_export_page():
    init_session_state()
    apply_custom_styles()
    st.title("Exportação de dados")
    st.caption(
        "Prepare seu arquivo em três etapas: conteúdo, empresas e período, formato. Confira a prévia antes de baixar."
    )
    st.subheader("1. O que você quer exportar?")
    descriptions = {
        "Demonstrações": "Contas contábeis detalhadas da CVM: DRE, balanço e fluxo de caixa. Uma linha por conta, empresa e período.",
        "Fundamentos": "Indicadores calculados: receita, lucro, patrimônio, margens e índices. Uma linha por empresa e período.",
        "Cotações": "Preços de abertura, máxima, mínima e fechamento, volume, quantidade e retornos por ativo e data.",
        "Pacote completo": "Reúne contas contábeis, indicadores, cotações e cadastro em tabelas separadas.",
        "Pesquisa: indicadores e componentes": "Base analítica com indicadores, proxies, componentes, corte de conhecimento, linhagem e motivos de indisponibilidade.",
        "Base documentada (Excel)": "Consulta de cobertura, dicionário e restrições definidos em configuração externa, com exportação reproduzível.",
    }
    kind = st.selectbox("Conteúdo do arquivo", list(descriptions), key="export_kind",
                        format_func=lambda k: {"Demonstrações": "Contas contábeis (DRE, balanço e fluxo de caixa)",
                                               "Fundamentos": "Indicadores financeiros calculados"}.get(k, k))
    st.info(descriptions[kind])
    if kind == "Base documentada (Excel)":
        from ui.documented_export import render_documented_export
        render_documented_export()
        return
    if kind == "Pesquisa: indicadores e componentes":
        render_analytical_export()
        return
    svc = ExportService()
    cfg = load_config()
    accounting = kind in ["Demonstrações", "Fundamentos", "Pacote completo"]
    quotes = kind in ["Cotações", "Pacote completo"]
    st.subheader("2. Empresas e período")
    mode = st.radio(
        "Empresas", ["Amostra", "Seleção manual", "Setor", "Todas"], horizontal=True
    )
    all_tickers = svc.get_all_active_tickers()
    if mode == "Amostra":
        tickers = svc.get_sample_tickers()
        st.caption(", ".join(tickers))
    elif mode == "Todas":
        tickers = None
        st.caption("Todas as empresas com ticker identificado.")
    elif mode == "Setor":
        sectors = svc.get_available_sectors()
        sector = st.selectbox("Setor", sectors)
        tickers = svc.get_tickers_by_sector(sector) if sector else []
    else:
        tickers = st.multiselect(
            "Tickers",
            all_tickers,
            default=[t for t in cfg.sample_tickers if t in all_tickers],
        )
        pasted = st.text_input("Adicionar tickers separados por vírgula")
        tickers = list(dict.fromkeys(tickers + svc.parse_pasted_tickers(pasted)))
    c1, c2 = st.columns(2)
    start = c1.date_input("Data inicial", value=date(cfg.period.start_year, 1, 1), format="DD/MM/YYYY")
    end = c2.date_input("Data final", value=date.today(), format="DD/MM/YYYY")
    frequency, consolidation, consolidation_label = "annual", None, "Preferir consolidado"
    statements = ["DRE", "BPA", "BPP", "DFC_MI"]
    interval, price_basis = "daily", "raw_unadjusted"
    comparability_threshold = 22
    if accounting:
        st.caption("O período filtra a data de encerramento contábil. São usadas as últimas versões disponíveis na base.")
        frequency = st.selectbox("Periodicidade contábil", ["annual", "quarterly"],
                                format_func=lambda x: "Anual" if x == "annual" else "Trimestral (trimestre isolado, inclui Q4)")
        comparability_threshold = st.slider(
            "Tolerância a revisões comparativas da CVM (%)",
            min_value=0,
            max_value=50,
            value=22,
            step=1,
            help="Define o percentual máximo aceito de reapresentação contábil comparativa entre períodos consecutivos para derivação de trimestres (padrão: 22%).",
            key="export_comparability_threshold"
        )
    if kind in ["Demonstrações", "Pacote completo"]:
        statements = st.multiselect("Contas que entrarão no arquivo",
                                    ["DRE", "BPA", "BPP", "DFC_MI", "DFC_MD"], default=statements,
                                    format_func=lambda x: {"DRE": "DRE — Resultado", "BPA": "Balanço — Ativos",
                                                           "BPP": "Balanço — Passivos e patrimônio líquido",
                                                           "DFC_MI": "Fluxo de caixa — Método indireto",
                                                           "DFC_MD": "Fluxo de caixa — Método direto"}[x])
        consolidation_label = st.selectbox("Regime contábil", ["Preferir consolidado", "Consolidado", "Individual"],
                                          help="Consolidado inclui controladas. Individual trata a entidade separadamente. A preferência usa individual quando não há consolidado.")
        consolidation = {"Preferir consolidado": None, "Consolidado": True, "Individual": False}[consolidation_label]
    if kind in ["Fundamentos", "Pacote completo"]:
        st.caption("Indicadores calculados: preferência por consolidado; individual quando ausente. O regime das contas detalhadas não altera esses indicadores.")
    if quotes:
        interval = st.selectbox("Frequência das cotações", ["daily", "weekly", "monthly"],
                                format_func=lambda x: {"daily": "Diária", "weekly": "Semanal", "monthly": "Mensal"}[x])
        price_basis = st.selectbox("Tratamento dos preços", list(BASES), format_func=BASES.get)
        if price_basis != "raw_unadjusted":
            st.warning("Ajuste limitado aos eventos cadastrados, com data-base no fim do período escolhido. A cobertura ainda não é certificada. Preços originais, fatores e fontes acompanham o arquivo.")
            with st.expander("Consultar eventos disponíveis para ajuste"):
                events = svc.md.query("SELECT ticker,event_type,ex_date,cash_value,adjustment_factor,source_reference FROM corporate_actions ORDER BY ticker,ex_date").data
                if events.is_empty():
                    st.info("Nenhum evento cadastrado. As colunas ajustadas ficarão vazias.")
                else:
                    st.dataframe(events, hide_index=True)
                    st.caption("Este cadastro pode estar incompleto. Ativos sem eventos não recebem fechamento ajustado.")
        else:
            st.caption("Preços originais da B3: retornos podem apresentar saltos em datas de eventos corporativos.")
    st.subheader("3. Formato e arquivo")
    fmt = st.selectbox("Formato", ["Excel", "CSV brasileiro", "CSV internacional", "Parquet"])
    st.caption({"Excel": "Uma aba por tabela, com valores numéricos prontos para análise no Excel.",
                "CSV brasileiro": "Separador ponto e vírgula; vírgula decimal; UTF-8 com BOM.",
                "CSV internacional": "Separador vírgula; ponto decimal; UTF-8.",
                "Parquet": "Formato comprimido com tipos preservados, recomendado para Python e grandes volumes."}[fmt])
    if fmt != "Excel":
        st.caption("Quando houver várias tabelas, o download será um ZIP com um arquivo por tabela, sem misturar estruturas diferentes.")
    st.markdown(f"**Sua seleção:** {kind} · {start:%d/%m/%Y} a {end:%d/%m/%Y} · {fmt}")
    st.caption("Empresas: " + (", ".join(tickers) if tickers is not None else "Todas as empresas com ticker identificado"))
    signature = (
        kind,
        tickers,
        str(start),
        str(end),
        frequency,
        consolidation_label,
        interval,
        price_basis,
        statements,
        fmt,
        comparability_threshold,
        str(cfg.storage.gold_dir),
    )
    signature = json.dumps(signature, ensure_ascii=False)
    invalid = (
        start > end
        or tickers == []
        or (kind in ["Demonstrações", "Pacote completo"] and not statements)
    )
    if invalid:
        st.warning("Revise a seleção de empresas, demonstrativos e datas.")
    if st.button(
        "Gerar exportação", type="primary", disabled=invalid, key="generate_export"
    ):
        try:
            with st.spinner("Consultando e preparando arquivo..."):
                sheets = {}
                if kind in ["Fundamentos", "Pacote completo"]:
                    frame = svc.export_panel_fundamentals(
                        tickers, start.year, end.year, frequency.upper()
                    )
                    if not frame.is_empty():
                        frame = frame.filter(
                            pl.col("reference_date")
                            .is_between(str(start), str(end))
                        )
                    sheets["Fundamentos"] = frame
                if kind in ["Demonstrações", "Pacote completo"]:
                    extracted = svc.export_statements_multi(
                        tickers,
                        statements,
                        start.year,
                        end.year,
                        frequency,
                        consolidation,
                    )
                    for name, frame in extracted.items():
                        if not frame.empty:
                            frame = frame[
                                frame["reference_date"]
                                .astype(str)
                                .between(str(start), str(end))
                            ]
                        sheets[name] = frame
                if kind in ["Cotações", "Pacote completo"]:
                    sheets["Cotacoes"] = svc.export_prices_panel(
                        tickers, str(start), str(end), interval, price_basis=price_basis
                    )
                if kind == "Pacote completo":
                    sheets["Cadastro"] = svc.export_companies_metadata(tickers)
                sheets = {
                    k: (v.to_pandas() if hasattr(v, "to_pandas") else v)
                    for k, v in sheets.items()
                    if len(v)
                }
                if not sheets:
                    st.session_state.pop("export_result", None)
                    st.warning("Nenhum registro encontrado para os filtros.")
                else:
                    warnings = []
                    if "Cotacoes" in sheets and "close_adjusted" in sheets["Cotacoes"]:
                        missing = sheets["Cotacoes"].loc[sheets["Cotacoes"]["close_adjusted"].isna(), "ticker"].unique()
                        if len(missing):
                            warnings.append("Sem fechamento ajustado por falta de eventos: " + ", ".join(missing))
                    if fmt == "Excel":
                        payload = svc.build_multisheet_excel(sheets)
                        extension = "xlsx"
                    else:
                        payload, extension = svc.build_table_files(sheets, fmt)
                    st.session_state["export_result"] = {
                        "signature": signature,
                        "warnings": warnings,
                        "payload": payload,
                        "extension": extension,
                        "counts": {k: len(f) for k, f in sheets.items()},
                        "previews": {k: f.head(25) for k, f in sheets.items()},
                    }
        except Exception as exc:
            st.session_state.pop("export_result", None)
            st.error(f"Não foi possível gerar a exportação: {exc}")
    result = st.session_state.get("export_result")
    if result and result["signature"] == signature:
        for warning in result.get("warnings", []):
            st.warning(warning)
        st.success(f"Arquivo pronto: {sum(result['counts'].values()):,} registros")
        st.download_button(
            "Baixar arquivo", result["payload"],
            file_name=f"marketdata_{start}_{end}.{result['extension']}",
            on_click="ignore", type="primary",
        )
        st.caption("Prévia: até 25 linhas por tabela. O arquivo contém todos os registros encontrados.")
        for name, frame in result["previews"].items():
            with st.expander(
                f"{name}: {result['counts'][name]:,} registros", expanded=True
            ):
                if name == "Cotacoes":
                    first = [c for c in ["ticker", "date", "close_raw", "close_adjusted", "adjustment_factor",
                                        "adjustment_coverage", "return_" + interval, "volume"] if c in frame]
                    frame = frame[first + [c for c in frame if c not in first]]
                st.dataframe(frame, hide_index=True)
    elif result:
        st.caption(
            "Filtros alterados. Gere uma nova exportação para atualizar o arquivo."
        )


def render_analytical_export():
    import os
    from pathlib import Path
    from marketdata.services.analytical_export import read_analytical, export_bytes
    path=st.text_input('Arquivo Parquet analítico',value=os.environ.get('MARKETDATA_ANALYTICAL_FILE',''),key='analytical_path')
    if not path or not Path(path).is_file():
        st.info('Informe o arquivo full_fundamentals.parquet da execução desejada. As contas CVM completas continuam na opção Contas contábeis.')
        return
    try:
        schema=pl.scan_parquet(path)
        identifiers=schema.select('company_id','variable').unique().collect()
        companies=st.multiselect('Companhias (vazio = todas)',sorted(identifiers['company_id'].unique()),key='analytical_companies')
        variables=st.multiselect('Indicadores e componentes (vazio = todos)',sorted(identifiers['variable'].unique()),key='analytical_variables')
        metadata=schema.collect_schema().names()
        kinds=[];methods=[];policies=[]
        if 'comparability_policy' in metadata:
            choices=sorted(schema.select('comparability_policy').unique().collect()['comparability_policy'].drop_nulls())
            policies=[st.selectbox('Política de comparabilidade',choices,key='analytical_policy')]
            st.caption('A exige evidência positiva. B é experimental e identifica hipóteses e verificações pendentes. A seleção não mistura as políticas.')
        if 'definition_kind' in metadata:
            kinds=st.multiselect('Natureza da definição (vazio = todas)',sorted(schema.select('definition_kind').unique().collect()['definition_kind'].drop_nulls()),key='analytical_kinds')
        if 'research_tax_method' in metadata:
            methods=st.multiselect('Método tributário da variante (filtra as linhas dessa variante)',sorted(schema.select('research_tax_method').unique().collect()['research_tax_method'].drop_nulls()),key='analytical_tax_methods')
        st.caption('Compare variantes com a mesma definição. roic_research é uma estimativa metodológica identificada; dívida financeira identificada não comprova inclusão de todos os arrendamentos. As definições anteriores permanecem separadas.')
        start=st.text_input('Encerramento inicial (AAAA-MM-DD, opcional)',key='analytical_start')
        end=st.text_input('Encerramento final (AAAA-MM-DD, opcional)',key='analytical_end')
        fmt=st.selectbox('Formato analítico',['parquet','csv'],key='analytical_format')
        signature=(path,Path(path).stat().st_mtime_ns,tuple(companies),tuple(variables),start,end,fmt,tuple(kinds),tuple(methods),tuple(policies))
        st.caption('Nulos, restrições e proxies permanecem na exportação. ROIC proxy não é ROIC operacional; FCF após Capex não é automaticamente FCFF ou FCFE.')
        if st.button('Preparar exportação analítica',key='analytical_generate'):
            frame=read_analytical(path,companies,variables,start or None,end or None,kinds,methods,policies=policies)
            st.session_state['analytical_result']=(signature,frame.head(100),frame.height,export_bytes(frame,fmt))
        result=st.session_state.get('analytical_result')
        if result and result[0]==signature:
            st.write(f'{result[2]:,} linhas; prévia das primeiras 100.');st.dataframe(result[1],hide_index=True)
            st.download_button('Baixar base analítica',result[3],file_name='analitica.'+fmt,key='analytical_download')
    except (OSError,ValueError,pl.exceptions.PolarsError) as exc:st.error(str(exc))


render_export_page()
