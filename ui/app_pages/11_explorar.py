"""Explorar a base didática e os painéis da entrega com leitura preguiçosa (scan_parquet), filtros e exportação do recorte."""
import io

import polars as pl
import streamlit as st

from marketdata.utils.dates import date_expr
from ui.utils import tables
from ui.utils.delivery import catalog_file, date_bounds, didactic_base, display_path, distinct, parquet_schema, research_scenarios

PAGE_ROWS = 500
MAX_EXPORT_ROWS = 300_000
PREFERRED = ["company_id", "name", "ticker", "sector", "macro_sector", "formation_date", "reference_date", "split", "return_future_pct",
             "return_future_pct_winsor", "excess_return_pct_winsor", "roa_pct", "roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets",
             "cfo_assets_pct_winsor", "revenue_growth_pct_winsor", "debt_assets_pct_winsor", "complete_basico", "complete_ampliado",
             "price_source", "janela_com_alerta"]

st.title("Explorar base e painel")
datasets = {}
scenarios = research_scenarios()
base = scenarios["principal"]["base"] if "principal" in scenarios else didactic_base()
if base is not None:
    datasets["Base didática: amostra principal"] = base / "base_principal.parquet"
    datasets["Base didática: arquivo do Gretl"] = base / "base_gretl.parquet"
if "criterios_anteriores" in scenarios:
    datasets["Base didática (critérios anteriores)"] = scenarios["criterios_anteriores"]["base"] / "base_principal.parquet"
for key, label in (("panel", "Painel contábil (point-in-time)"), ("panel_restated", "Painel reapresentado")):
    path = catalog_file(key)
    if path is not None:
        datasets[label] = path
datasets = {k: v for k, v in datasets.items() if v.is_file()}
if not datasets:
    st.info("Nenhum arquivo da entrega encontrado. Confira o catálogo na página Entrega atual.", icon=":material/info:")
    st.stop()

with st.container(border=True):
    label = st.selectbox("Conjunto", list(datasets), key="explore_dataset")
    path = datasets[label]
    schema = dict(parquet_schema(path))
    st.caption(f"{display_path(path)} · {len(schema)} colunas")

    filters = []
    left, right = st.columns(2)
    if "company_id" in schema:
        names = ["company_id"] + (["name"] if "name" in schema else [])
        companies = distinct(path, names)
        labels = {r["company_id"]: (f"{r['name']} ({r['company_id']})" if "name" in r and r["name"] else r["company_id"]) for r in companies.iter_rows(named=True)}
        chosen = left.multiselect("Empresas", sorted(labels, key=lambda c: labels[c]), format_func=labels.get, key="explore_companies",
                                  placeholder="Todas as empresas")
        if chosen:
            filters.append(pl.col("company_id").is_in(chosen))
    date_columns = [c for c in ("formation_date", "reference_date", "signal_date") if c in schema]
    if date_columns:
        date_column = right.selectbox("Data para o filtro", date_columns, format_func=tables.label, key="explore_date_column")
        bounds = date_bounds(path, date_column)
        if bounds[0] is not None:
            period = right.date_input("Período", (bounds[0], bounds[1]), min_value=bounds[0], max_value=bounds[1], format="DD/MM/YYYY", key="explore_period")
            if isinstance(period, (tuple, list)) and len(period) == 2:  # while picking, the widget may hold only the start
                filters.append(date_expr(date_column, schema[date_column]).is_between(period[0], period[1]))
    flags = [c for c in ("complete_ampliado", "complete_basico") if c in schema]
    if flags:
        sample = st.segmented_control("Amostra", ["Todas as linhas"] + [f"Só {c}" for c in flags], default="Todas as linhas", required=True,
                                      key="explore_sample", help="complete_*: linhas com todas as regressoras do conjunto.")
        if sample != "Todas as linhas":
            filters.append(pl.col(sample.removeprefix("Só ")))
    default = [c for c in PREFERRED if c in schema] or list(schema)[:15]
    with st.expander("Colunas exibidas e exportadas", icon=":material/view_column:"):
        columns = st.multiselect("Colunas", list(schema), default=default, key="explore_columns")
if not columns:
    st.info("Escolha ao menos uma coluna.")
    st.stop()

query = pl.scan_parquet(path)
for f in filters:
    query = query.filter(f)
total = query.select(pl.len()).collect().item()
companies_n = query.select(pl.col("company_id").n_unique()).collect().item() if "company_id" in schema else None
st.markdown(f"**{total:,} linhas**".replace(",", ".") + (f" · {companies_n} empresas" if companies_n is not None else ""))
pages = max(1, -(-total // PAGE_ROWS))
page = 1
if pages > 1:
    page = st.number_input(f"Página (de {pages}, {PAGE_ROWS} linhas cada)", min_value=1, max_value=pages, value=1, key="explore_page")
shown = query.select(columns).slice((page - 1) * PAGE_ROWS, PAGE_ROWS).collect()
st.dataframe(shown, hide_index=True, column_config=tables.column_config(shown), alt=f"{label}: recorte filtrado")

signature = (label, tuple(columns), total, tuple(str(f) for f in filters))  # a download only matches the filters that produced it
with st.container(horizontal=True, vertical_alignment="center"):
    if total > MAX_EXPORT_ROWS:
        st.caption(f"Para exportar, filtre até {MAX_EXPORT_ROWS:,} linhas.".replace(",", "."))
    elif st.button("Preparar recorte (CSV)", key="explore_export", icon=":material/table_view:"):
        buffer = io.BytesIO()
        query.select(columns).collect().write_csv(buffer)
        st.session_state["explore_csv"] = (signature, buffer.getvalue())
    cached = st.session_state.get("explore_csv")
    if cached and cached[0] == signature:
        st.download_button("Baixar CSV", cached[1], file_name="recorte.csv", mime="text/csv", key="explore_download", type="primary",
                           icon=":material/download:")
