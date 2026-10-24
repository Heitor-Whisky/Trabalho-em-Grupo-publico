"""Resultados do estudo: estimação (dentro e fora da amostra), básico × ampliado na mesma amostra, cenários, funil de exclusões
e a comparação da amostra principal com o cenário conjunto dos critérios anteriores (chaves joint_previous_criteria_* do catálogo)."""
import polars as pl
import streamlit as st

from ui.components import nav
from ui.utils import tables
from ui.utils.delivery import criteria_comparison, didactic_base, display_path, estimation_folders, read_csv, read_json, research_scenarios
from ui.utils.labels import APPLICATION, DEPENDENT, MODELS, SAMPLES, SETS, VARIANTS, WINSOR, version_label

PAIRS = {"basico_x_ampliado": "básico × ampliado", "ampliado_x_mercado": "ampliado × mercado"}


def pick(frame, column, labels, key, text):
    """Select box over the values of a column, with readable labels; filters the frame."""
    if frame is None or column not in frame.columns:
        return frame
    values = sorted(frame[column].drop_nulls().unique().to_list(), key=str)
    if not values:
        return frame
    choice = st.selectbox(text, values, format_func=lambda v: labels.get(v, v), key=key)
    return frame.filter(pl.col(column) == choice)


def filters(frame, specs, prefix):
    """Uma linha de seletores (coluna, rótulos, sufixo da chave, texto) só com as colunas presentes no arquivo."""
    specs = [s for s in specs if frame is not None and s[0] in frame.columns]
    if not specs:
        return frame
    for column, spec in zip(st.columns(len(specs)), specs):
        with column:
            frame = pick(frame, spec[0], spec[1], f"{prefix}_{spec[2]}", spec[3])
    return frame


def select(frame, columns):
    return frame.select([c for c in columns if c in frame.columns])


ROBUSTNESS = [("winsorizacao", WINSOR, "winsor", "Winsorização"), ("variante", VARIANTS, "variant", "Variante")]

st.title("Resultados do estudo")
scenarios = research_scenarios()
scenario = "principal"
if len(scenarios) >= 2:
    scenario = st.segmented_control("Amostra", list(scenarios), format_func=lambda s: scenarios[s]["label"], default="principal",
                                    required=True, key="res_scenario")
base = scenarios[scenario]["base"] if scenario in scenarios else didactic_base()
folders = estimation_folders(base, scenario)
estimation = folders.get("Estimação")

if base is None and not folders:
    st.info("Nenhuma base didática nem estimação encontrada no catálogo. As etapas da pesquisa podem ser refeitas em Tarefas em segundo plano.",
            icon=":material/info:")
    nav.link("app_pages/13_tarefas.py")
    st.stop()

st.caption(f"{scenarios.get(scenario, {}).get('label', 'Amostra principal')} · base {version_label(base)}: {display_path(base) if base else 'não encontrada no catálogo'}. "
           "Resultados descritivos, sem ajuste para múltiplos testes nem custos de transação.")
summary = read_json(estimation / "resumo.json") if estimation else None
if summary:
    with st.expander("Resumo da estimação", icon=":material/summarize:"):
        tables.kv({"Linhas da base": summary.get("linhas_base"), "Início do teste fora da amostra": summary.get("inicio_teste"),
                   "Mínimos de treino": summary.get("minimos_treino"), "Linhas do conjunto mercado": (summary.get("linhas_mercado") or {}).get("base"),
                   "Arquivo da base": summary.get("base")})

inside_tab, outside_tab, same_tab, scenario_tab, funnel_tab, criteria_tab = st.tabs(
    ["Dentro da amostra", "Fora da amostra", "Básico × ampliado", "Cenários", "Funil de exclusões", "Critérios anteriores × principal"])

with inside_tab:
    frame = read_csv(estimation / "dentro_da_amostra.csv") if estimation else None
    if frame is None:
        st.info("Resultados da estimação não encontrados (estimar.py da pasta data/audits/estimacao_*).")
    else:
        frame = filters(frame, ROBUSTNESS, "res_in")  # v12.3: dimensões de robustez
        frame = filters(frame, [("amostra", SAMPLES, "sample", "Amostra"), ("dependente", DEPENDENT, "dep", "Variável dependente"),
                                ("conjunto", SETS, "set", "Conjunto de regressoras")], "res_in")
        tables.show(select(frame.with_columns(pl.col("modelo").replace(MODELS)), ["modelo", "variavel", "coef", "ep", "t", "p", "n", "companhias", "r2"]),
                    alt="Coeficientes estimados dentro da amostra")
        st.caption("Erros-padrão agrupados por empresa; Fama-MacBeth com Newey-West.")
with outside_tab:
    frame = read_csv(estimation / "fora_da_amostra.csv") if estimation else None
    if frame is None:
        st.info("Resultados fora da amostra não encontrados.")
    else:
        frame = filters(frame, ROBUSTNESS, "res_out")
        frame = filters(frame, [("amostra", SAMPLES, "sample", "Amostra"), ("dependente", DEPENDENT, "dep", "Variável dependente")], "res_out")
        shown = frame.with_columns(pl.col("modelo").replace(MODELS), pl.col("conjunto").replace(SETS))
        tables.show(select(shown, ["conjunto", "modelo", "minimo_treino", "r2_fora", "acerto_sinal", "n", "companhias"]),
                    formats={"r2_fora": "percent"}, alt="Avaliação fora da amostra")
        st.caption("Janela expansiva; teste de 2020 em diante; referência: média histórica do treino. R² negativo: o modelo não supera a média.")
with same_tab:
    folder = folders.get("Básico × ampliado na mesma amostra")
    frame = read_csv(folder / "comparacao_mesma_amostra.csv") if folder else None
    if frame is None:
        st.info("Comparação na mesma amostra não encontrada (comparar_mesma_amostra.py)."
                + (" O cenário dos critérios anteriores não tem essa comparação." if scenario != "principal" else ""))
    else:
        frame = filters(frame, [("par", PAIRS, "pair", "Par de conjuntos"), ("amostra", SAMPLES, "sample", "Amostra"),
                                ("dependente", DEPENDENT, "dep", "Variável dependente")], "res_same")
        shown = frame.with_columns(pl.col("modelo").replace(MODELS), pl.col("aplicacao_minimo").replace(APPLICATION))
        tables.show(select(shown, ["minimo_treino", "aplicacao_minimo", "modelo", "n", "delta_r2", "dm_p", "cw_p"]),
                    formats={"delta_r2": "percent"}, alt="Ganho de R² fora da amostra do conjunto maior sobre o menor")
        st.caption("Ganho de R²: R² fora da amostra do conjunto maior menos o do menor, nas mesmas observações.")
        checks = (read_json(folder / "resumo.json") or {}).get("conferencias") or []
        if checks:
            ok = all(all(v for v in c.values() if isinstance(v, bool)) for c in checks)
            (st.success if ok else st.error)(f"Conferências automáticas: {len(checks)} combinações, " + ("todas passam." if ok else "há falhas."))
with scenario_tab:
    frame = read_csv(base / "sensibilidade.csv") if base else None
    if frame is None:
        st.info("sensibilidade.csv não encontrado na base didática.")
    else:
        main = frame.filter(pl.col("scenario") == "main")["observations"]
        reference = int(main[0]) if main.len() else None
        if reference is not None:
            frame = frame.with_columns((pl.col("observations") - reference).alias("diferenca_para_principal"))
        tables.show(select(frame, ["scenario", "observations", "companies", "diferenca_para_principal"]), alt="Observações por cenário de sensibilidade")
        st.caption("Cada cenário refaz a preparação (filtros e maturação). Os filtros diretos do Gretl não refazem a maturação.")
with funnel_tab:
    frame = read_csv(base / "filtros_perdas.csv") if base else None
    if frame is None:
        st.info("filtros_perdas.csv não encontrado na base didática.")
    else:
        lost = frame.filter(pl.col("removed") > 0)
        if lost.height:
            st.bar_chart(lost.to_pandas(), x="step", y="removed", horizontal=True, x_label="Observações removidas", y_label="")
        tables.show(select(frame, ["step", "explanation", "removed", "remaining", "companies"]), alt="Funil de exclusões da base didática")
with criteria_tab:
    path = criteria_comparison()
    frame = read_csv(path)
    if frame is None:
        st.info("Comparação com os critérios anteriores não encontrada no catálogo (joint_previous_criteria_comparison).")
    else:
        st.caption("Mesmas especificações estimadas na amostra principal (v14.1), no cenário conjunto dos critérios anteriores e na v14.")
        frame = filters(frame, [("dependente", DEPENDENT, "dep", "Variável dependente"), ("conjunto", SETS, "set", "Conjunto de regressoras"),
                                ("modelo", MODELS, "model", "Modelo")], "res_crit")
        versions = {"v14_1": "v14.1 (principal)", "criterios_anteriores": "critérios anteriores", "v14": "v14"}
        labels = {f"{m}_{v}": f"{t} · {text}" for v, text in versions.items() for m, t in (("coef", "Coef."), ("t", "t"), ("n", "N"))}
        formats = {f"coef_{v}": "%.4f" for v in versions} | {f"t_{v}": "%.2f" for v in versions} | {f"n_{v}": "localized" for v in versions}
        tables.show(select(frame, ["variavel"] + [f"{m}_{v}" for v in versions for m in ("coef", "t", "n")]), labels=labels, formats=formats,
                    alt="Coeficientes da amostra principal e do cenário dos critérios anteriores")
        outside = read_csv(path.parent / "comparacao_fora_da_amostra.csv")
        if outside is not None:
            st.markdown("**Fora da amostra**")
            outside = filters(outside, [("dependente", DEPENDENT, "out_dep", "Variável dependente (fora da amostra)")], "res_crit")
            out_labels = {"r2_v14_1": "R² · v14.1 (principal)", "n_v14_1": "N · v14.1 (principal)",
                          "r2_criterios_anteriores": "R² · critérios anteriores", "n_criterios_anteriores": "N · critérios anteriores"}
            tables.show(select(outside.with_columns(pl.col("modelo").replace(MODELS), pl.col("conjunto").replace(SETS)),
                               ["conjunto", "modelo", "minimo_treino"] + list(out_labels)), labels=out_labels,
                        formats={"r2_v14_1": "percent", "r2_criterios_anteriores": "percent"}, alt="R² fora da amostra nas duas amostras")
        keys = (read_json(path.parent / "resumo_comparacao.json") or {}).get("chaves") or {}
        if keys:
            with st.expander("Chaves do cenário conjunto", icon=":material/key:"):
                tables.kv({"Observações (critérios anteriores)": keys.get("criterios_anteriores"), "Empresas": keys.get("companhias"),
                           "Observações da auditoria": keys.get("auditoria"), "Contidas na amostra principal": keys.get("contidas_na_principal"),
                           "Completas no ampliado": keys.get("ampliado"), "Completas no mercado": keys.get("mercado"),
                           "Só na entrega": len(keys.get("so_na_entrega") or []), "Só na auditoria": len(keys.get("so_na_auditoria") or [])})
