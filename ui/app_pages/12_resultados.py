"""Resultados do estudo na amostra principal da entrega vigente: tabela principal, estimação (dentro e fora da amostra), básico × ampliado
na mesma amostra, cenários e funil de exclusões (chaves didactic_base, estimation_results, same_sample_comparison, main_specification e
main_specification_table do catálogo). Abre na especificação principal; uma entrega sem a tabela principal ou sem as colunas do
agrupamento duplo continua abrindo, com as abas e colunas que tem."""
import polars as pl
import streamlit as st

from marketdata.utils.paths import localizar
from ui.components import nav
from ui.utils import tables
from ui.utils.delivery import (catalog_file, csv_problem, didactic_base, display_path, estimation_folders, main_specification, read_csv, read_json,
                               show_catalog_problem)
from ui.utils.labels import APPLICATION, DEPENDENT, MODELS, RESULT_COLUMNS, SAMPLES, SETS, VARIANTS, WINSOR, version_label

PAIRS = {"basico_x_ampliado": "básico × ampliado", "ampliado_x_mercado": "ampliado × mercado"}
TWO_WAY = {"ep_duplo": "ep", "t_duplo": "t", "p_duplo_t": "p_t"}  # coluna do agrupamento duplo: a de Fama-MacBeth, que não tem duplo
SPEC = main_specification()
MAIN = {"amostra": SPEC["sample"], "dependente": SPEC["dependent"], "winsorizacao": SPEC["winsorization"], "variante": SPEC["variant"]}


def load(path, missing):
    """A tabela da aba; sem ela, diz se o arquivo falta ou se existe e não pôde ser lido."""
    problem = csv_problem(path)
    if problem:
        st.error(f"{display_path(path)} existe, mas não pôde ser lido: {problem}", icon=":material/error:")
        return None
    frame = read_csv(path)
    if frame is None:
        st.info(missing, icon=":material/info:")
    return frame


def pick(frame, column, labels, key, text):
    """Select box over the values of a column, with readable labels, opening on the main specification; filters the frame."""
    if frame is None or column not in frame.columns:
        return frame
    values = sorted(frame[column].drop_nulls().unique().to_list(), key=str)
    if not values:
        return frame
    index = values.index(MAIN[column]) if MAIN.get(column) in values else 0
    choice = st.selectbox(text, values, index=index, format_func=lambda v: labels.get(v, v), key=key)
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


def relabel(frame, *columns):
    """Códigos das colunas presentes trocados pelos rótulos; column é (coluna, rótulos)."""
    return frame.with_columns([pl.col(c).replace(labels) for c, labels in columns if c in frame.columns])


def main_inference(frame):
    """Inferência principal (tabela, colunas, legenda): painéis com agrupamento duplo e Fama-MacBeth com Newey-West, a regra de t_principal em
    marketdata/estimation/analyses.py. Uma estimação sem as colunas do duplo mostra as colunas dela, agrupadas por empresa."""
    if not {*TWO_WAY, *TWO_WAY.values()} <= set(frame.columns):
        return frame, ["ep", "t", "p"], "Erros-padrão agrupados por empresa; Fama-MacBeth com Newey-West."
    fama_macbeth = pl.col("modelo") == "fama_macbeth"
    frame = frame.with_columns([pl.when(fama_macbeth).then(pl.col(fm).cast(pl.Float64, strict=False)).otherwise(pl.col(two).cast(pl.Float64, strict=False)).alias(two)
                                for two, fm in TWO_WAY.items()])
    return frame, list(TWO_WAY), f"Painéis: {SPEC['t_panel']}, por empresa e data. Fama-MacBeth: {SPEC['t_fama_macbeth']}. Valor-p: {SPEC['p_value']}."


ROBUSTNESS = [("winsorizacao", WINSOR, "winsor", "Winsorização"), ("variante", VARIANTS, "variant", "Variante")]

st.title("Resultados do estudo")
base = didactic_base()
folders = estimation_folders()
estimation = folders.get("Estimação")

if base is None and not folders:
    if not show_catalog_problem():
        st.info("Nenhuma base didática nem estimação encontrada no catálogo. As etapas da pesquisa podem ser refeitas em Tarefas em segundo plano.",
                icon=":material/info:")
    nav.link("app_pages/13_tarefas.py")
    st.stop()

st.caption(f"Amostra principal · base {version_label(base)}: {display_path(base) if base else 'não encontrada no catálogo'}. "
           "Resultados descritivos, sem ajuste para múltiplos testes nem custos de transação.")
summary = read_json(estimation / "resumo.json") if estimation else None
if summary:
    with st.expander("Resumo da estimação", icon=":material/summarize:"):
        tables.kv({"Linhas da base": summary.get("linhas_base"), "Início do teste fora da amostra": summary.get("inicio_teste"),
                   "Mínimos de treino": summary.get("minimos_treino"), "Linhas do conjunto mercado": (summary.get("linhas_mercado") or {}).get("base"),
                   "Arquivo da base": summary.get("base")})

main_table = catalog_file("main_specification_table")
*main_tab, inside_tab, outside_tab, same_tab, scenario_tab, funnel_tab = st.tabs(
    (["Tabela principal"] if main_table is not None else []) + ["Dentro da amostra", "Fora da amostra", "Básico × ampliado", "Cenários", "Funil de exclusões"])

if main_table is not None:
    with main_tab[0]:
        frame = load(main_table, "Tabela principal não encontrada (etapa analises de python -m marketdata estimate).")
        if frame is not None:
            frame = filters(frame, [("conjunto", SETS, "set", "Conjunto de regressoras")], "res_main")
            tables.show(select(relabel(frame, ("modelo", MODELS)), ["modelo", "variavel", "coef", "t_principal", "p_principal_student", "p_holm", "p_bh", "n", "companhias", "datas", "r2"]),
                        labels=RESULT_COLUMNS, alt="Tabela principal do estudo")
            st.caption(f"Especificação principal: {SAMPLES.get(SPEC['sample'], SPEC['sample'])}; {DEPENDENT.get(SPEC['dependent'], SPEC['dependent'])}; winsorização "
                       f"{WINSOR.get(SPEC['winsorization'], SPEC['winsorization'])}. t principal: painéis, {SPEC['t_panel']}; Fama-MacBeth, {SPEC['t_fama_macbeth']}. "
                       f"Valor-p: {SPEC['p_value']}.")
with inside_tab:
    frame = load(estimation / "dentro_da_amostra.csv" if estimation else None, "Resultados da estimação não encontrados (python -m marketdata estimate, em Tarefas em segundo plano).")
    if frame is not None:
        frame = filters(frame, ROBUSTNESS, "res_in")  # v12.3: dimensões de robustez
        frame = filters(frame, [("amostra", SAMPLES, "sample", "Amostra"), ("dependente", DEPENDENT, "dep", "Variável dependente"),
                                ("conjunto", SETS, "set", "Conjunto de regressoras")], "res_in")
        frame, inference, legend = main_inference(frame)
        tables.show(select(frame.with_columns(pl.col("modelo").replace(MODELS)), ["modelo", "variavel", "coef", *inference, "n", "companhias", "r2"]),
                    labels=RESULT_COLUMNS, alt="Coeficientes estimados dentro da amostra")
        st.caption(legend)
with outside_tab:
    frame = load(estimation / "fora_da_amostra.csv" if estimation else None, "Resultados fora da amostra não encontrados.")
    if frame is not None:
        frame = filters(frame, ROBUSTNESS, "res_out")
        frame = filters(frame, [("amostra", SAMPLES, "sample", "Amostra"), ("dependente", DEPENDENT, "dep", "Variável dependente")], "res_out")
        shown = frame.with_columns(pl.col("modelo").replace(MODELS), pl.col("conjunto").replace(SETS))
        tables.show(select(shown, ["conjunto", "modelo", "minimo_treino", "r2_fora", "acerto_sinal", "n", "companhias"]),
                    formats={"r2_fora": "percent"}, alt="Avaliação fora da amostra")
        st.caption("Janela expansiva; teste de 2020 em diante; referência: média histórica do treino. R² negativo: o modelo não supera a média.")
with same_tab:
    folder = folders.get("Básico × ampliado na mesma amostra")
    frame = load(folder / "comparacao_mesma_amostra.csv" if folder else None, "Comparação na mesma amostra não encontrada (etapa mesma_amostra de python -m marketdata estimate).")
    if frame is not None:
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
    frame = load(localizar(base / "sensibilidade.csv") if base else None, "sensibilidade.csv não encontrado na base didática.")
    if frame is not None:
        main = frame.filter(pl.col("scenario") == "main")["observations"]
        reference = int(main[0]) if main.len() else None
        if reference is not None:
            frame = frame.with_columns((pl.col("observations") - reference).alias("diferenca_para_principal"))
        tables.show(select(frame, ["scenario", "observations", "companies", "diferenca_para_principal"]), alt="Observações por cenário de sensibilidade")
        st.caption("Cada cenário refaz a preparação (filtros e maturação). Os filtros diretos do Gretl não refazem a maturação.")
with funnel_tab:
    frame = load(localizar(base / "filtros_perdas.csv") if base else None, "filtros_perdas.csv não encontrado na base didática.")
    if frame is not None:
        lost = frame.filter(pl.col("removed") > 0)
        if lost.height:
            st.bar_chart(lost.to_pandas(), x="step", y="removed", horizontal=True, x_label="Observações removidas", y_label="")
        tables.show(select(frame, ["step", "explanation", "removed", "remaining", "companies"]), alt="Funil de exclusões da base didática")
