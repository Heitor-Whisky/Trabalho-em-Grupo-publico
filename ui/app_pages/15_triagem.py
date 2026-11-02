"""Triagem: um corte de todas as companhias em uma data, só com o que se sabia nela, por indicadores ou por múltiplos."""
from datetime import date

import polars as pl
import streamlit as st

from ui.utils import leitura, tables

HIDDEN = {"company_id", "knowledge_date", "current_name", "current_sector", "formation_date", "capitalizacao_corrigida"}

st.title("Triagem")
st.caption("Cada companhia aparece com o último demonstrativo conhecido na data. Nome e setor são os de hoje: não use para reconstruir o universo de uma data antiga.")
release = leitura.choose()
f = leitura.available(release)
if f is None:
    st.stop()
queue = leitura.pending(release)
if queue is not None:
    st.info(f"Release vivo: {queue['company_id'].n_unique()} companhias têm itens na fila de curadoria. Os múltiplos e o mercado continuam os da v17.", icon=":material/rule:")

mode = st.segmented_control("Tipo de corte", ["Indicadores", "Múltiplos"], default="Indicadores", key="triagem_modo")
if mode == "Múltiplos":
    with st.form("triagem_multiplos", border=True):
        day = st.date_input("Fim de trimestre", value=date(2026, 6, 30), min_value=date(2011, 6, 30), max_value=date(2026, 6, 30), format="DD/MM/YYYY", key="triagem_data_multiplos", width=180)
        st.form_submit_button("Consultar", icon=":material/search:")
    frame = leitura.guarded(lambda: leitura.multiples(release, day.isoformat()))
    note = f"Múltiplos em {day.isoformat()}: valor de mercado da data sobre o demonstrativo conhecido nela. EV sem não controladores. Base negativa fica vazia."
else:
    options = sorted(f.indicators) + [c for c in ("roe_total_ttm", "roa_ttm", "ebit_margin_ttm", "net_margin_ttm", "ebitda_margin", "revenue_ttm_yoy", "revenue_ttm", "ebit_ttm", "assets") if c in f.schema]
    with st.form("triagem_indicadores", border=True):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            day = st.date_input("Data", value=date(2026, 9, 30), min_value=date(2011, 1, 1), format="DD/MM/YYYY", key="triagem_data", width=160)
            age = st.number_input("Idade máxima do demonstrativo, em dias", value=200, min_value=1, step=10, key="triagem_idade", width=260)
        names = st.multiselect("Indicadores", options, default=[n for n in leitura.DEFAULT_SCREEN if n in options], key="triagem_variaveis")
        free = st.text_input("Razão livre, opcional", placeholder="ebit_ttm / assets", key="triagem_razao", help="Só colunas contábeis, números, + - * / e pos().")
        st.form_submit_button("Consultar", icon=":material/search:")
    wanted = tuple(names) + ((free.strip(),) if free.strip() else ())
    if not wanted:
        st.info("Escolha ao menos um indicador.", icon=":material/info:")
        st.stop()
    frame = leitura.guarded(lambda: leitura.cut(release, wanted, day.isoformat(), int(age)))
    note = f"Corte conhecido em {day.isoformat()}, com demonstrativos de até {int(age)} dias."

if frame is None:
    st.stop()
if "current_sector" in frame.columns:
    sectors = st.multiselect("Setor de hoje", sorted(frame["current_sector"].drop_nulls().unique().to_list()), key="triagem_setores", placeholder="Todos")
    if sectors:
        frame = frame.filter(pl.col("current_sector").is_in(sectors))
st.caption(f"{frame.height} companhias. {note}")
identity = {"ticker": "Papel", "current_name": "Companhia", "current_sector": "Setor de hoje", "reference_date": "Referência"}
first, last = ["ticker", "current_name"], ["current_sector", "reference_date"]
shown = frame.select(*[c for c in first if c in frame.columns], *[c for c in frame.columns if c not in identity and c not in HIDDEN], *[c for c in last if c in frame.columns])
tables.show(shown, alt="Corte de companhias", height=520, labels=identity)
st.download_button("Baixar planilha do corte", leitura.screen_excel(release, frame, note), file_name=f"triagem_{day.isoformat()}_{release}.xlsx", icon=":material/download:", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", on_click="ignore")
