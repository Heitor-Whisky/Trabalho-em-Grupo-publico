"""Ficha da companhia pela camada de leitura: identidade na data, indicadores, série, origem de cada número e planilha."""
from datetime import date

import polars as pl
import streamlit as st

from ui.components import kpi
from ui.utils import leitura, tables
from ui.utils.formatting import format_currency, format_multiple, format_percent

MONEY = ["revenue_ttm", "ebit_ttm", "ebitda_ttm", "net_income_total_ttm", "cfo_ttm", "assets", "equity_total", "net_debt_identified"]
CHART = {"Receita TTM": "revenue_ttm", "EBIT TTM": "ebit_ttm", "Lucro líquido TTM": "net_income_total_ttm", "FCO TTM": "cfo_ttm", "Ativo": "assets", "PL": "equity_total", "Dívida líquida": "net_debt_identified"}


def money(value):
    if value is None:
        return "—"
    return format_currency(value / 1e9, decimals=1, scale_label="bi") if abs(value) >= 1e9 else format_currency(value / 1e6, decimals=1, scale_label="mi")


st.title("Ficha da companhia")
release = leitura.choose()
st.caption(f"Dados do release {release}, primeiro divulgado, desde 2011. Financeiras não fazem parte da base.")
f = leitura.available(release)
if f is None:
    st.stop()
queue = leitura.pending(release)

with st.container(border=True, horizontal=True, vertical_alignment="bottom"):
    company = st.text_input("Empresa", value=st.query_params.get("empresa", ""), key="ficha_empresa", placeholder="Ticker, nome, CNPJ ou código CVM", width=360)
    day = st.date_input("Só o que se sabia em", key="ficha_data", value=None, min_value=date(2011, 1, 1), max_value=date(2026, 12, 31), format="DD/MM/YYYY", width=180, help="Vazio: tudo o que o release tem.")
if not company.strip():
    st.info("Informe uma empresa para abrir a ficha.", icon=":material/search:")
    st.stop()
as_of = day.isoformat() if day else None
data = leitura.guarded(lambda: leitura.sheet(release, company.strip(), as_of))
if data is None:
    st.stop()

identity, coverage = data.identity, data.coverage
st.subheader(identity["current_name"])
st.caption(f"{identity['company_id']} · CVM {identity['cvm']} · {identity['current_sector']} (setor de hoje) · Símbolos na data: {', '.join(identity['tickers']) or 'nenhum negociado'}")
if queue is not None:
    mine = queue.filter(pl.col("company_id") == identity["company_id"])
    if mine.height:
        st.warning(f"{mine.height} itens na fila de curadoria deste release: documentos novos que nenhuma regra feita à mão revisou. Confira antes de usar.", icon=":material/rule:")
        st.dataframe(mine.select("reference_date", "document_id", "detector", "detalhe"), hide_index=True)
if coverage["last"] is None:
    st.warning("Nenhum demonstrativo conhecido nesta data.", icon=":material/warning:")
    st.stop()

cells = {r["variable"]: r for r in data.indicators.iter_rows(named=True)}
value = lambda name: (cells.get(name) or {}).get("value")
kpi.metric_row([{"label": "Receita TTM", "value": money(value("revenue_ttm"))}, {"label": "EBIT TTM", "value": money(value("ebit_ttm"))}, {"label": "Lucro líquido TTM", "value": money(value("net_income_total_ttm"))},
                {"label": "ROE", "value": format_percent(value("roe_total_ttm"), is_fraction=True)}, {"label": "Dívida líquida/EBITDA", "value": format_multiple(value("net_debt_ebitda"))}])
st.caption(f"Demonstrativo de {coverage['last']}. {coverage['references']} demonstrativos, desde {coverage['first']}. Traço: sem valor no release ou ainda não conhecido na data.")
shown = [{"Indicador": r["label"], "Valor": money(r["value"]) if r["variable"] in MONEY else ("—" if r["value"] is None else format_multiple(r["value"], decimals=4).removesuffix("x")), "Conhecido em": r["known_from"] or "—", "Rota": r["route"] or "—"}
         for r in data.indicators.iter_rows(named=True)]
st.table(shown, border="horizontal", hide_index=True)

st.subheader("Série")
chosen = st.pills("Variáveis", list(CHART), selection_mode="multi", default=["Receita TTM", "EBIT TTM"], key="ficha_serie")
if chosen:
    names = tuple(CHART[c] for c in chosen)
    long = leitura.guarded(lambda: leitura.series(release, identity["company_id"], names, as_of))
    if long is not None and long.height:
        labels = {v: k for k, v in CHART.items()}
        wide = long.pivot(on="variable", index="reference_date", values="value").sort("reference_date").to_pandas().set_index("reference_date").rename(columns=labels) / 1e6
        st.line_chart(wide, y_label="R$ milhões", x_label="Referência")

st.subheader("Origem de um número")
with st.container(horizontal=True, vertical_alignment="bottom"):
    variable = st.selectbox("Variável", MONEY, format_func=lambda v: (cells.get(v) or {}).get("label") or v, key="ficha_origem_variavel", width=320)
    dates = leitura.guarded(lambda: leitura.series(release, identity["company_id"], (variable,), as_of))
    references = [] if dates is None else dates["reference_date"].sort(descending=True).to_list()
    reference = st.selectbox("Referência", references, key="ficha_origem_referencia", width=180)
if reference:
    rows = leitura.guarded(lambda: leitura.origin(release, identity["company_id"], reference, variable))
    if rows is not None and rows.height:
        cell = rows.row(0, named=True)
        tables.kv({"Valor": cell["value"], "Situação": cell["status"], "Rota": cell["calculation_route"], "Evidência": cell["evidence_class"], "Fórmula": cell["formula"], "Documentos": "; ".join(cell["component_documents"] or [])})
    elif rows is not None:
        st.info("Sem linhagem para esta célula.", icon=":material/info:")

workbook = leitura.guarded(lambda: leitura.company_excel(release, identity["company_id"], as_of))
if workbook:
    st.download_button("Baixar planilha da companhia", workbook, file_name=f"ficha_{identity['company_id']}_{release}.xlsx", icon=":material/download:", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", on_click="ignore")
