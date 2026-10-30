"""Exportação de dados em três etapas (conteúdo, empresas e período, formato), com o resultado preservado entre os reruns."""

from datetime import date
import json
import pandas as pd
import polars as pl
from marketdata.analytics.price_adjustments import BASES
import streamlit as st
from marketdata.services.export_service import ExportService
from marketdata.config import load_config
from ui.utils import tables
from ui.utils.delivery import sandbox_generation
from ui.utils.session import init_session_state


def warn_local_generation(container):
    """Contas, indicadores, cotações e o pacote completo vêm da geração local, que pode ser uma amostra pequena; não são a base do estudo."""
    sandbox = sandbox_generation()
    origin = f"da geração local {sandbox['generation']}" if sandbox else "da geração local"
    size = f", uma amostra de {len(sandbox['tickers'])} papéis ({', '.join(sandbox['tickers'])})" if sandbox and sandbox["small"] else ""
    container.warning(f"Este conteúdo vem {origin}{size}, não da base da pesquisa. Para os dados do estudo, use Explorar base e painel "
                      "ou o conteúdo Base documentada (Excel).", icon=":material/warning:")


def render_export_page():
    init_session_state()
    st.title("Exportação de dados")
    st.caption(
        "Prepare seu arquivo em três etapas: conteúdo, empresas e período, formato. Confira a prévia antes de baixar."
    )
    step1 = st.container(border=True)
    step1.subheader("1. O que você quer exportar?", icon=":material/inventory_2:")
    descriptions = {
        "Demonstrações": "Contas contábeis detalhadas da CVM: DRE, balanço e fluxo de caixa. Uma linha por conta, empresa e período.",
        "Fundamentos": "Indicadores calculados: receita, lucro, patrimônio, margens e índices. Uma linha por empresa e período.",
        "Cotações": "Preços de abertura, máxima, mínima e fechamento, volume, quantidade e retornos por ativo e data.",
        "Pacote completo": "Reúne contas contábeis, indicadores, cotações e cadastro em tabelas separadas.",
        "Pesquisa: indicadores e componentes": "Base analítica com indicadores, proxies, componentes, corte de conhecimento, linhagem e motivos de indisponibilidade.",
        "Base documentada (Excel)": "Consulta de cobertura, dicionário e restrições definidos em configuração externa, com exportação reproduzível.",
    }
    kind = step1.selectbox("Conteúdo do arquivo", list(descriptions), key="export_kind",
                           format_func=lambda k: {"Demonstrações": "Contas contábeis (DRE, balanço e fluxo de caixa)",
                                                  "Fundamentos": "Indicadores financeiros calculados"}.get(k, k))
    step1.caption(descriptions[kind])
    if kind == "Base documentada (Excel)":
        from ui.documented_export import render_documented_export
        with step1:
            render_documented_export()
        return
    if kind == "Pesquisa: indicadores e componentes":
        with step1:
            render_analytical_export()
        return
    warn_local_generation(step1)
    svc = ExportService()
    cfg = load_config()
    accounting = kind in ["Demonstrações", "Fundamentos", "Pacote completo"]
    quotes = kind in ["Cotações", "Pacote completo"]
    step2 = st.container(border=True)
    step2.subheader("2. Empresas e período", icon=":material/business:")
    with step2:
        tickers, start, end, frequency, consolidation, consolidation_label, statements, interval, price_basis = choose_scope(svc, cfg, kind, accounting, quotes)
    step3 = st.container(border=True)
    step3.subheader("3. Formato e arquivo", icon=":material/description:")
    with step3:
        generate(svc, cfg, kind, tickers, start, end, frequency, consolidation, consolidation_label, statements, interval, price_basis)


def choose_scope(svc, cfg, kind, accounting, quotes):
    mode = st.segmented_control(
        "Empresas", ["Amostra", "Seleção manual", "Setor", "Todas"], default="Amostra", required=True, key="export_companies_mode"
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
        sector = st.selectbox("Setor", sectors, key="export_sector")
        tickers = svc.get_tickers_by_sector(sector) if sector else []
    else:
        tickers = st.multiselect(
            "Tickers",
            all_tickers,
            default=[t for t in cfg.sample_tickers if t in all_tickers],
            key="export_tickers",
        )
        pasted = st.text_input("Adicionar tickers separados por vírgula", key="export_pasted")
        tickers = list(dict.fromkeys(tickers + svc.parse_pasted_tickers(pasted)))
    c1, c2 = st.columns(2)
    start = c1.date_input("Data inicial", value=date(cfg.period.start_year, 1, 1), format="DD/MM/YYYY")
    end = c2.date_input("Data final", value=date.today(), format="DD/MM/YYYY")
    frequency, consolidation, consolidation_label = "annual", None, "Preferir consolidado"
    statements = ["DRE", "BPA", "BPP", "DFC_MI"]
    interval, price_basis = "daily", "raw_unadjusted"
    if accounting:
        st.caption("O período filtra a data de encerramento contábil. São usadas as últimas versões disponíveis na base.")
        frequency = st.segmented_control("Periodicidade contábil", ["annual", "quarterly"], default="annual", required=True, key="export_frequency",
                                         format_func=lambda x: "Anual" if x == "annual" else "Trimestral (trimestre isolado, inclui Q4)")
    if kind in ["Demonstrações", "Pacote completo"]:
        statements = st.multiselect("Contas que entrarão no arquivo",
                                    ["DRE", "BPA", "BPP", "DFC_MI", "DFC_MD"], default=statements, key="export_statements",
                                    format_func=lambda x: {"DRE": "DRE: resultado", "BPA": "Balanço: ativos",
                                                           "BPP": "Balanço: passivos e patrimônio líquido",
                                                           "DFC_MI": "Fluxo de caixa: método indireto",
                                                           "DFC_MD": "Fluxo de caixa: método direto"}[x])
        consolidation_label = st.selectbox("Regime contábil", ["Preferir consolidado", "Consolidado", "Individual"],
                                          help="Consolidado inclui controladas. Individual trata a entidade separadamente. A preferência usa individual quando não há consolidado.")
        consolidation = {"Preferir consolidado": None, "Consolidado": True, "Individual": False}[consolidation_label]
    if kind in ["Fundamentos", "Pacote completo"]:
        st.caption("Indicadores calculados: preferência por consolidado; individual quando ausente. O regime das contas detalhadas não altera esses indicadores.")
    if quotes:
        interval = st.segmented_control("Frequência das cotações", ["daily", "weekly", "monthly"], default="daily", required=True, key="export_interval",
                                        format_func=lambda x: {"daily": "Diária", "weekly": "Semanal", "monthly": "Mensal"}[x])
        price_basis = st.selectbox("Tratamento dos preços", list(BASES), format_func=BASES.get)
        if price_basis != "raw_unadjusted":
            st.warning("Ajuste limitado aos eventos cadastrados, com data-base no fim do período escolhido. A cobertura ainda não é certificada. Preços originais, fatores e fontes acompanham o arquivo.")
            events_box = st.expander("Consultar eventos disponíveis para ajuste", icon=":material/event:", key="export_events_open", on_change="rerun")
            with events_box:
                if events_box.open:  # the event table is read only when the panel is open
                    events = svc.md.query("SELECT ticker,event_type,ex_date,cash_value,adjustment_factor,source_reference FROM corporate_actions ORDER BY ticker,ex_date").data
                    if events.is_empty():
                        st.info("Nenhum evento cadastrado. As colunas ajustadas ficarão vazias.")
                    else:
                        tables.show(events, alt="Eventos corporativos cadastrados")
                        st.caption("Este cadastro pode estar incompleto. Ativos sem eventos não recebem fechamento ajustado.")
        else:
            st.caption("Preços originais da B3: retornos podem apresentar saltos em datas de eventos corporativos.")
    return tickers, start, end, frequency, consolidation, consolidation_label, statements, interval, price_basis


def generate(svc, cfg, kind, tickers, start, end, frequency, consolidation, consolidation_label, statements, interval, price_basis):
    fmt = st.segmented_control("Formato", ["Excel", "CSV brasileiro", "CSV internacional", "Parquet"], default="Excel", required=True, key="export_format")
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
        "Gerar exportação", type="primary", disabled=invalid, key="generate_export", icon=":material/build:"
    ):
        try:
            with st.status("Consultando e preparando o arquivo…", expanded=False) as progress:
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
                progress.update(label="Consulta concluída", state="complete")
        except Exception as exc:
            st.session_state.pop("export_result", None)
            st.error(f"Não foi possível gerar a exportação: {exc}")
    result = st.session_state.get("export_result")
    if result and result["signature"] == signature:
        for warning in result.get("warnings", []):
            st.warning(warning)
        st.success(f"Arquivo pronto: {sum(result['counts'].values()):,} registros".replace(",", "."), icon=":material/check_circle:")
        st.download_button(
            "Baixar arquivo", result["payload"],
            file_name=f"marketdata_{start}_{end}.{result['extension']}",
            on_click="ignore", type="primary", icon=":material/download:",
        )
        st.caption("Prévia: até 25 linhas por tabela. O arquivo contém todos os registros encontrados.")
        for name, frame in result["previews"].items():
            with st.expander(
                f"{name}: {result['counts'][name]:,} registros".replace(",", "."), expanded=True
            ):
                if name == "Cotacoes":
                    first = [c for c in ["ticker", "date", "close_raw", "close_adjusted", "adjustment_factor",
                                        "adjustment_coverage", "return_" + interval, "volume"] if c in frame]
                    frame = frame[first + [c for c in frame if c not in first]]
                tables.show(frame, alt=f"Prévia da tabela {name}")
    elif result:
        st.caption(
            "Filtros alterados. Gere uma nova exportação para atualizar o arquivo."
        )


def render_analytical_export():
    import os
    from pathlib import Path
    from marketdata.services.analytical_export import read_analytical, export_bytes
    from ui.components.pickers import absolute, path_picker
    from ui.utils.delivery import distinct, parquet_schema
    path = path_picker('Arquivo Parquet analítico', ['data/audits/*/pit/reintegrado/analytical_long.parquet',
                                                     'data/audits/*/restated/reintegrado/analytical_long.parquet'],
                       key='analytical_pick', text_key='analytical_path', catalog_keys=('analytical_long', 'analytical_long_restated'),
                       text_value=os.environ.get('MARKETDATA_ANALYTICAL_FILE') or '')
    path = str(absolute(path)) if path else path
    if not path or not Path(path).is_file():
        st.info('Escolha o arquivo analytical_long.parquet da rodada desejada (o da entrega atual vem primeiro na lista). '
                'As contas CVM completas continuam na opção Contas contábeis.', icon=':material/info:')
        return
    if Path(path).stat().st_size > 500_000_000:
        st.caption('Arquivo grande: escolha empresas e indicadores antes de exportar; a leitura é feita só do recorte.')
    try:
        identifiers = distinct(Path(path), ['company_id', 'variable'])
        left, right = st.columns(2)
        companies = left.multiselect('Empresas', sorted(identifiers['company_id'].unique()), key='analytical_companies', placeholder='Todas as empresas')
        variables = right.multiselect('Indicadores e componentes', sorted(identifiers['variable'].unique()), key='analytical_variables',
                                      placeholder='Todos os indicadores')
        metadata = [name for name, _ in parquet_schema(Path(path))]
        kinds = []; methods = []; policies = []
        if 'comparability_policy' in metadata:
            choices = sorted(distinct(Path(path), ['comparability_policy'])['comparability_policy'].drop_nulls())
            policies = [st.selectbox('Política de comparabilidade', choices, key='analytical_policy')]
            st.caption('A exige evidência positiva. B é experimental e identifica hipóteses e verificações pendentes. A seleção não mistura as políticas.')
        if 'definition_kind' in metadata:
            kinds = st.multiselect('Natureza da definição', sorted(distinct(Path(path), ['definition_kind'])['definition_kind'].drop_nulls()),
                                   key='analytical_kinds', placeholder='Todas')
        if 'research_tax_method' in metadata:
            methods = st.multiselect('Método tributário da variante (filtra as linhas dessa variante)',
                                     sorted(distinct(Path(path), ['research_tax_method'])['research_tax_method'].drop_nulls()),
                                     key='analytical_tax_methods', placeholder='Todos')
        st.caption('Compare variantes com a mesma definição. roic_research é uma estimativa metodológica identificada; dívida financeira identificada não comprova '
                   'inclusão de todos os arrendamentos. As definições anteriores permanecem separadas.')
        left, middle, right = st.columns(3)
        start = left.text_input('Encerramento inicial (AAAA-MM-DD, opcional)', key='analytical_start')
        end = middle.text_input('Encerramento final (AAAA-MM-DD, opcional)', key='analytical_end')
        fmt = right.selectbox('Formato analítico', ['parquet', 'csv'], key='analytical_format')
        signature = (path, Path(path).stat().st_mtime_ns, tuple(companies), tuple(variables), start, end, fmt, tuple(kinds), tuple(methods), tuple(policies))
        st.caption('Nulos, restrições e proxies permanecem na exportação. ROIC proxy não é ROIC operacional; FCF após Capex não é automaticamente FCFF ou FCFE.')
        if st.button('Preparar exportação analítica', key='analytical_generate', icon=':material/build:'):
            with st.spinner('Lendo o recorte…'):
                frame = read_analytical(path, companies, variables, start or None, end or None, kinds, methods, policies=policies)
                st.session_state['analytical_result'] = (signature, frame.head(100), frame.height, export_bytes(frame, fmt))
        result = st.session_state.get('analytical_result')
        if result and result[0] == signature:
            st.markdown(f'**{result[2]:,} linhas**'.replace(',', '.') + ' · prévia das primeiras 100.')
            tables.show(result[1], alt='Prévia da base analítica')
            st.download_button('Baixar base analítica', result[3], file_name='analitica.' + fmt, key='analytical_download', type='primary',
                               icon=':material/download:')
    except (OSError, ValueError, pl.exceptions.PolarsError) as exc:
        st.error(str(exc))


render_export_page()
