"""Resultados do estudo: estimação (dentro e fora da amostra), básico × ampliado na mesma amostra, cenários e funil de exclusões."""
import polars as pl
import streamlit as st

from ui.utils.delivery import didactic_base, estimation_folders, read_json

MODELS = {"mqo_efeito_data": "MQO com efeito de data", "efeitos_fixos_companhia_data": "Efeitos fixos de empresa e data", "fama_macbeth": "Fama-MacBeth",
          "mqo_agrupado": "MQO agrupado", "efeitos_fixos": "Efeitos fixos"}
SETS = {"basico": "básico", "ampliado": "ampliado"}
DEPENDENT = {"retorno": "retorno de 3 meses", "excesso_ibov": "excesso sobre o Ibovespa"}
SAMPLES = {"completa": "amostra completa", "sem_novas_v11": "sem as companhias novas da v11"}
APPLICATION = {"so_teste": "só no teste", "treino_e_teste": "no treino e no teste"}


def read_csv(path):
    return pl.read_csv(path, infer_schema_length=10000) if path.is_file() else None


def pick(frame, column, labels, key, text):
    """Select box over the values of a column, with readable labels; filters the frame."""
    if frame is None or column not in frame.columns:
        return frame
    values = sorted(frame[column].drop_nulls().unique().to_list(), key=str)
    if not values:
        return frame
    choice = st.selectbox(text, values, format_func=lambda v: labels.get(v, v), key=key)
    return frame.filter(pl.col(column) == choice)


st.title("Resultados do estudo")
base = didactic_base()
folders = estimation_folders(base)
st.caption("Resultados descritivos, sem ajuste para múltiplos testes nem custos de transação. Base: " + (str(base) if base else "não encontrada no catálogo"))
inside_tab, outside_tab, same_tab, scenario_tab, funnel_tab = st.tabs(
    ["Dentro da amostra", "Fora da amostra", "Básico × ampliado", "Cenários", "Funil de exclusões"])

estimation = folders.get("Estimação")
with inside_tab:
    frame = read_csv(estimation / "dentro_da_amostra.csv") if estimation else None
    if frame is None:
        st.info("Resultados da estimação não encontrados (estimar.py da pasta data/audits/estimacao_*).")
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            frame = pick(frame, "amostra", SAMPLES, "res_in_sample", "Amostra")
        with c2:
            frame = pick(frame, "dependente", DEPENDENT, "res_in_dep", "Variável dependente")
        with c3:
            frame = pick(frame, "conjunto", SETS, "res_in_set", "Conjunto de regressoras")
        st.dataframe(frame.with_columns(pl.col("modelo").replace(MODELS)).select([c for c in ["modelo", "variavel", "coef", "ep", "t", "p", "n", "companhias", "r2"] if c in frame.columns]),
                     hide_index=True)
        st.caption("Erros-padrão agrupados por empresa; Fama-MacBeth com Newey-West.")
with outside_tab:
    frame = read_csv(estimation / "fora_da_amostra.csv") if estimation else None
    if frame is None:
        st.info("Resultados fora da amostra não encontrados.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            frame = pick(frame, "amostra", SAMPLES, "res_out_sample", "Amostra")
        with c2:
            frame = pick(frame, "dependente", DEPENDENT, "res_out_dep", "Variável dependente")
        shown = frame.with_columns(pl.col("modelo").replace(MODELS), pl.col("conjunto").replace(SETS), (pl.col("r2_fora") * 100).alias("r2_fora_pct"))
        st.dataframe(shown.select([c for c in ["conjunto", "modelo", "minimo_treino", "r2_fora_pct", "acerto_sinal", "n", "companhias"] if c in shown.columns]), hide_index=True)
        st.caption("Janela expansiva; teste de 2020 em diante; referência: média histórica do treino. R² negativo: o modelo não supera a média.")
with same_tab:
    folder = folders.get("Básico × ampliado na mesma amostra")
    frame = read_csv(folder / "comparacao_mesma_amostra.csv") if folder else None
    if frame is None:
        st.info("Comparação na mesma amostra não encontrada (comparar_mesma_amostra.py).")
    else:
        c1, c2 = st.columns(2)
        with c1:
            frame = pick(frame, "amostra", SAMPLES, "res_same_sample", "Amostra")
        with c2:
            frame = pick(frame, "dependente", DEPENDENT, "res_same_dep", "Variável dependente")
        shown = frame.with_columns(pl.col("modelo").replace(MODELS), pl.col("aplicacao_minimo").replace(APPLICATION), (pl.col("delta_r2") * 100).alias("ganho_r2_pp"))
        st.dataframe(shown.select([c for c in ["minimo_treino", "aplicacao_minimo", "modelo", "n", "ganho_r2_pp", "dm_p", "cw_p"] if c in shown.columns]), hide_index=True)
        summary = read_json(folder / "resumo.json") or {}
        checks = summary.get("conferencias") or []
        if checks:
            ok = all(all(v for v in c.values() if isinstance(v, bool)) for c in checks)
            (st.success if ok else st.error)(f"Conferências automáticas: {sum(1 for _ in checks)} combinações, " + ("todas passam." if ok else "há falhas."))
with scenario_tab:
    frame = read_csv(base / "sensibilidade.csv") if base else None
    if frame is None:
        st.info("sensibilidade.csv não encontrado na base didática.")
    else:
        main = frame.filter(pl.col("scenario") == "main")["observations"]
        reference = int(main[0]) if main.len() else None
        if reference is not None:
            frame = frame.with_columns((pl.col("observations") - reference).alias("diferenca_para_principal"))
        st.dataframe(frame.select([c for c in ["scenario", "observations", "companies", "diferenca_para_principal"] if c in frame.columns]), hide_index=True)
        st.caption("Cada cenário refaz a preparação (filtros e maturação). Os filtros diretos do Gretl não refazem a maturação.")
with funnel_tab:
    frame = read_csv(base / "filtros_perdas.csv") if base else None
    if frame is None:
        st.info("filtros_perdas.csv não encontrado na base didática.")
    else:
        lost = frame.filter(pl.col("removed") > 0)
        st.bar_chart(lost.to_pandas(), x="step", y="removed", horizontal=True)
        st.dataframe(frame.select([c for c in ["step", "explanation", "removed", "remaining", "companies"] if c in frame.columns]), hide_index=True)
