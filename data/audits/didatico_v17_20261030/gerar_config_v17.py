"""Gera a configuração da base v17: examples/prepare_didactic_panel_v17.json, a da v16.2 (já achatada) com os insumos e as regras da v17, e
examples/prepare_didactic_panel_v17_fco_antes_ponte.json, a mesma sem a substituição do FCO.

Executar da raiz, depois da trava da formação v17 e dos passos de metadados, revisões conhecidas, marcas e regra B3 desta pasta:
python data/audits/didatico_v17_20261030/gerar_config_v17.py
Com --rascunho <pasta>, grava lá sem conferir insumos (para ler a configuração antes da rodada).
Cada troca confere o que encontrou: um valor inesperado ou uma contagem diferente falha.
- inputs: formação, linhagem, marcas, regra B3, painel e base anterior da v17; alertas e correções de valor desta pasta;
- bm com equity_controlling no numerador e a regra de PL <= 0 sobre ele; ln_bm com log_ratio; bm_pl_total com o PL total, para a robustez da Fase 6. As três listas de
  features dos cenários recebem a mesma troca, senão feature_sets citaria regressora ausente; bm_com_pl_negativo guarda o seu bm sem positive_numerator;
- feature_sets: mercado sem ln_assets e com ln_bm; mercado_anterior, a especificação da v16.2 (bm_pl_total e dois tamanhos), para a decomposição da Fase 6;
- cenários: bm_pl_total e bm_nivel_dois_tamanhos novos; sem_cfo_ponte, sem_cfo_ponte_na, sem_ttm_rotas_divergentes, sem_capitalizacao_v17_corrigida e sem_sucessao_v17 por marca;
  sem_mills, sem_datas_alem_do_painel e sem_escala_suspeita retirados. sem_escala_suspeita nasce da marca de qualidade, e por isso a marca sai (coluna escala_suspeita e
  scale_alert); o portão continua com escala_na_base. A coluna v12_mills fica;
- valores antigos do FCO: um cenário de preparação só relê as linhas, e a correção de valor roda antes. A base paralela de prepare_didactic_panel_v17_fco_antes_ponte.json é
  essa base, inteira, para a estimação da Fase 6; a linha sem_cfo_ponte de sensibilidade conta as linhas sem a marca;
- GPA com +39,27%: extra_row_scenarios.replaced_rows, que troca o retorno sem mudar a amostra; a mesma linha vai à variante retorno_alternativo da estimação;
- revenue_growth_period.review_starts, formation_known_date, quality_gate com strict_checks, quantity_excursion e reference_capitalization;
- maturity_predecessors alinhado aos pares de sucessão, com a Rumo (curadoria/sucessoes/linhas_previstas_fase4.json);
- dicionário e restricoes_gretl atualizados.
Saídas: as duas configurações. A v16.2 não é editada.
"""
import copy
import json
import sys
from pathlib import Path

import polars as pl

from _v17 import CAPITALIZATION, CURADORIA, D162, FORMATION_DIR, O, PANEL, ROOT

EXAMPLES = ROOT / "examples"
SOURCE = EXAMPLES / "prepare_didactic_panel_v16_2.json"
TARGET = EXAMPLES / "prepare_didactic_panel_v17.json"
TARGET_BEFORE = EXAMPLES / "prepare_didactic_panel_v17_fco_antes_ponte.json"
PAIRS = CURADORIA / "sucessoes/linhas_previstas_fase4.json"
OUTPUT = "../data/exports/mestrado_didatico_v17_20261030"
OUTPUT_BEFORE = "../data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030"
METHOD, METHOD_BEFORE = "didactic-panel-17", "didactic-panel-17-fco-antes-ponte"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()

BM_DEFINITION = "Book-to-market: patrimônio líquido dos controladores da demonstração da linha sobre o valor de mercado no mês da formação"
BM_FORMULA = "patrimônio líquido dos controladores / valor de mercado"
BM_LIMITATION = ("Patrimônio dos controladores (2.03 − 2.03.09 no consolidado; 2.03 do individual em escopo individual) da linhagem contábil, conhecido na formação, e valor de mercado do "
                 "FF3 (capitalização corrigida da v12.3, da v15.3 e da v17), que só cobre a controladora; nulo com patrimônio dos controladores menor ou igual a zero (convenção de "
                 "Fama-French); o cenário bm_com_pl_negativo mantém o patrimônio negativo; bm_pl_total é a versão com o patrimônio total, a da v16.2.")
LN_BM = {"source": "equity_controlling", "denominator": "market_value", "name": "ln_bm", "transform": "log_ratio", "required": False, "component_units": {"equity_controlling": "BRL"},
         "definition": "Logaritmo natural do book-to-market, com o patrimônio líquido dos controladores: regressora principal do conjunto mercado",
         "formula": "ln(patrimônio líquido dos controladores / valor de mercado)", "unit": "log da razão",
         "limitation": "Nulo com patrimônio dos controladores ou valor de mercado menor ou igual a zero, as mesmas linhas de bm. A troca de bm em nível por ln_bm é posterior aos resultados "
                       "da v16.2, e assim foi declarada (docs/pesquisa/ESPECIFICACAO_V17.md)."}
BM_TOTAL = {"source": "equity_total", "denominator": "market_value", "name": "bm_pl_total", "transform": "ratio", "required": False, "component_units": {"equity_total": "BRL"},
            "definition": "Book-to-market com o patrimônio líquido total, com não controladores (o bm da v16.2)", "formula": "patrimônio líquido total / valor de mercado", "unit": "razão",
            "limitation": "Robustez: o numerador inclui os não controladores, e o valor de mercado só cobre a controladora. Nulo com patrimônio total menor ou igual a zero.", "positive_numerator": True}
NEW_EXPORTS = ["equity_controlling", "equity_noncontrolling", "market_value_reference", "mom_12_1_compound", "mom_compound_mark", "return_to_last_trade_3m", "last_trade_date_3m", "benchmark_filled_3m"]
NEW_GRETL = {"equity_controlling": "equity_controlling", "equity_noncontrolling": "equity_noncontrolling", "ln_bm": "ln_bm", "ln_bm_winsor": "ln_bm_w", "bm_pl_total": "bm_pl_total",
             "bm_pl_total_winsor": "bm_pl_total_w", "complete_mercado_anterior": "complete_market_prev", "market_value_reference": "mv_reference"}
NEW_SCENARIO_FLAGS = [
    ["sem_cfo_ponte", "cfo_ponte_substituida", "Sem as linhas em que o FCO TTM foi substituído pela ponte em base única (nível 1 da regra dos três níveis; os valores antigos estão na base mestrado_didatico_v17_fco_antes_ponte)"],
    ["sem_cfo_ponte_na", "cfo_ponte_na", "Sem as linhas em que o FCO TTM ficou NA (nível 2 da regra dos três níveis); elas já estão fora dos conjuntos com FCO"],
    ["sem_ttm_rotas_divergentes", "ttm_rotas_divergentes", "Sem as linhas com TTM em que a soma aceita preenche rotas divergentes (rota acumulada não adotada; B5 encerrada em 30/10/2026)"],
    ["sem_capitalizacao_v17_corrigida", "capitalizacao_v17_corrigida", "Sem as linhas com valor de mercado corrigido por documento na v17"],
    ["sem_sucessao_v17", "sucessao_v17", "Sem as linhas dos 5 sucessores cujo beta usa meses da antecessora (TIMS3, AESB3, SRNA3, AURE3, SMLS3)"]]
NEW_DICTIONARY = [
    {"variable": "equity_controlling", "definition": "Patrimônio líquido dos controladores", "unit": "BRL", "formula": "2.03 − 2.03.09 no consolidado; 2.03 do individual em escopo individual",
     "limitation": "NA no consolidado sem a linha 2.03.09 ou com ela restrita."},
    {"variable": "equity_noncontrolling", "definition": "Participação dos não controladores (conta 2.03.09)", "unit": "BRL", "formula": "2.03.09",
     "limitation": "O formulário individual não tem a conta: NA em escopo individual, nunca zero."},
    {"variable": "market_value_reference", "definition": "Capitalização de referência do mês da formação (mktcap_serie_v2 do FF3)", "unit": "BRL", "formula": "",
     "limitation": "Só para o portão (capitalizacao_referencia); não é gabarito: a curadoria da v17 achou erros na própria série."},
    {"variable": "mom_12_1_compound", "definition": "Momento 12-1 composto entre segmentos de ajuste, sem a barra do evento", "unit": "razão", "formula": "",
     "limitation": "Cenário; mom_12_1 não muda. Só preenche o que o momento encadeado deixa nulo."},
    {"variable": "mom_compound_mark", "definition": "Marca do momento composto", "unit": "categoria", "formula": "", "limitation": "segmentos_compostos quando mom_12_1_compound vem da composição."},
    {"variable": "return_to_last_trade_3m", "definition": "Retorno até o último negócio da janela que perdeu a saída", "unit": "razão", "formula": "",
     "limitation": "Cenário de deslistagem; o retorno da linha continua nulo."},
    {"variable": "last_trade_date_3m", "definition": "Data do último negócio de return_to_last_trade_3m", "unit": "data", "formula": "", "limitation": ""},
    {"variable": "benchmark_filled_3m", "definition": "Extremo da janela sem fechamento do índice, preenchido pelo último fechamento em até 5 dias", "unit": "booleano", "formula": "",
     "limitation": "O caso conhecido é 2012-01-02, sessão vazia do ^BVSP no provedor."},
    {"variable": "complete_mercado_anterior", "definition": "Linha completa na especificação de mercado da v16.2 (ampliado + ln_me, bm_pl_total, mom_pct e beta_capm)", "unit": "booleano", "formula": "",
     "limitation": "Robustez e decomposição da Fase 6. Todas as regressoras do conjunto finitas, conhecidas na formação, consistentes e sem escopo misto."},
    {"variable": "cfo_ponte_substituida", "definition": "O FCO TTM da demonstração foi substituído pela ponte em base única (nível 1)", "unit": "booleano", "formula": "exercício anterior + acumulado corrente − comparativo do mesmo documento",
     "limitation": "O valor respeita o corte de informação, mas a escolha das linhas usou o reapresentado: validação curada, não regra mecânica. Cenário sem_cfo_ponte."},
    {"variable": "cfo_ponte_na", "definition": "O FCO TTM da demonstração ficou NA: nenhum valor conhecido na data confere (nível 2)", "unit": "booleano", "formula": "", "limitation": "Cenário sem_cfo_ponte_na."},
    {"variable": "ttm_rotas_divergentes", "definition": "Alguma variável TTM da demonstração é soma aceita com rotas divergentes", "unit": "booleano", "formula": "",
     "limitation": "Predicado da revisão geral de 30/10/2026 (1.503 células na v16.2, nenhuma de FCO); inclui ebit_ttm e net_income_owners_ttm, que não entram em regressora. Cenário sem_ttm_rotas_divergentes."},
    {"variable": "capitalizacao_v17_corrigida", "definition": "O valor de mercado da formação foi corrigido por documento entregue até a data (curadoria da v17)", "unit": "booleano", "formula": "",
     "limitation": "data/research/ff3_capitalizacao_v17_20261030 (correcoes_capitalizacao_v17.csv); 77 formações. Cenário sem_capitalizacao_v17_corrigida."},
    {"variable": "sucessao_v17", "definition": "Linha de um dos 5 sucessores da v17 com beta que usa meses da antecessora", "unit": "booleano", "formula": "",
     "limitation": "Relação de troca provada em documento (curadoria/sucessoes). O momento só volta na TIMS3: os demais precisariam de ponte de preço. Cenário sem_sucessao_v17."}]
GPA = {"label": "gpa_20201231_asai3_mar21", "note": "GPA 31/12/2020 com +39,27% (ASAI3 de 01/03/2021) no lugar de +42,52% (ASAI3 mantida até a saída): a linha continua na amostra principal, e só o retorno muda.",
       "rows": [{"company_id": "BR_CVM_014826", "formation_date": "2020-12-31", "return_pct": 39.27}]}
GRETL_NOTE = ["Os filtros abaixo (smpl ... --restrict) só retiram as linhas marcadas; não refazem nenhuma outra regra.",
              "Os cenários de sensibilidade.csv preparam a base de novo e podem mudar outras linhas: para reproduzir um cenário, use sensibilidade.csv.",
              "Mínimo de 20 na amostra comum: minimo_20_obs_principal_na_comum conta o mínimo na principal e recorta a comum; minimo_20_obs_comum conta dentro da comum.",
              "v11.3: a janela da Smiles S.A. de 30/06/2017 (posterior à incorporação) não está nesta base; a sensibilidade com_continuidade_economica_smiles",
              "está em sensibilidade.csv e a linha está na base v11.2."]


def one(items, test, what):
    found = [x for x in items if test(x)]
    if len(found) != 1:
        raise SystemExit(f"{what}: {len(found)} itens, esperado 1")
    return found[0]


def update_features(features, where):
    """bm on the controllers' equity, plus ln_bm and bm_pl_total right after it, keeping each scenario's own keys of bm."""
    bm = one(features, lambda f: f["name"] == "bm", f"bm em {where}")
    if bm["source"] != "equity_total" or bm["component_units"] != {"equity_total": "BRL"}:
        raise SystemExit(f"bm inesperado em {where}")
    bm.update(source="equity_controlling", component_units={"equity_controlling": "BRL"}, definition=BM_DEFINITION, formula=BM_FORMULA, limitation=BM_LIMITATION)
    at = features.index(bm)
    features[at + 1:at + 1] = [copy.deepcopy(LN_BM), copy.deepcopy(BM_TOTAL)]


def scenarios(cfg):
    items = cfg["sensitivity_scenarios"]
    with_features = [(label, patch) for label, patch in items if "features" in patch]
    if [label for label, _ in with_features] != ["crescimento_ttm_no_corte", "ampliado_obrigatorio", "bm_com_pl_negativo"]:
        raise SystemExit(f"cenários com features inesperados: {[label for label, _ in with_features]}")
    for label, patch in with_features:
        update_features(patch["features"], label)
    removed = [x for x in items if x[0] == "sem_datas_alem_do_painel"]
    if len(removed) != 1:
        raise SystemExit("cenário sem_datas_alem_do_painel não achado")
    items.remove(removed[0])
    total = copy.deepcopy(cfg["features"])
    bm = one(total, lambda f: f["name"] == "bm", "bm")
    bm.update(source="equity_total", component_units={"equity_total": "BRL"})
    sets = copy.deepcopy(cfg["feature_sets"])
    sets["mercado"] = [x if x != "bm_pl_total" else "bm" for x in sets["mercado_anterior"]]
    items += [["bm_pl_total", {"features": total}], ["bm_nivel_dois_tamanhos", {"feature_sets": sets}]]


def flags(cfg):
    items = cfg["scenario_flags"]
    mills = one(items, lambda x: x[0] == "sem_mills", "sem_mills")
    items.remove(mills)
    clash = {x[0] for x in items} & {x[0] for x in NEW_SCENARIO_FLAGS}
    if clash:
        raise SystemExit(f"cenários já existentes: {clash}")
    items += NEW_SCENARIO_FLAGS
    quality = cfg["quality_flags"]["flags"]
    quality.remove(one(quality, lambda f: f["name"] == "escala_suspeita", "escala_suspeita"))


def sets(cfg):
    fs = cfg["feature_sets"]
    old = list(fs["mercado"])
    if "ln_assets" not in old or "bm" not in old:
        raise SystemExit(f"conjunto mercado inesperado: {old}")
    fs["mercado_anterior"] = ["bm_pl_total" if x == "bm" else x for x in old]
    fs["mercado"] = ["ln_bm" if x == "bm" else x for x in old if x != "ln_assets"]
    co = cfg["collinearity_sets"]
    previous = list(co["mercado"])
    co["mercado_anterior"] = ["bm_pl_total_winsor" if x == "bm_winsor" else x for x in previous]
    co["mercado"] = ["ln_bm_winsor" if x == "bm_winsor" else x for x in previous if x != "ln_assets"]
    w = cfg["winsorization"]["columns"]
    at = w.index("bm")
    w[at + 1:at + 1] = ["ln_bm", "bm_pl_total"]
    e = cfg["estimation_columns"]
    at = e.index("bm_winsor")
    e[at + 1:at + 1] = ["ln_bm_winsor", "bm_pl_total_winsor"]


def dictionary(cfg):
    entries = cfg["dictionary"]
    clash = {d["variable"] for d in entries} & {d["variable"] for d in NEW_DICTIONARY}
    if clash:
        raise SystemExit(f"variáveis já no dicionário: {clash}")
    entries += copy.deepcopy(NEW_DICTIONARY)
    market = one(entries, lambda d: d["variable"] == "complete_mercado", "complete_mercado")
    market.update(definition="Linha completa no conjunto mercado (ampliado sem ln_assets, mais ln_me, ln_bm, mom_pct e beta_capm)",
                  limitation="Todas as regressoras do conjunto finitas, conhecidas na formação, consistentes e sem escopo misto.")
    mills = one(entries, lambda d: d["variable"] == "v12_mills", "v12_mills")
    if "sem_mills" not in mills["limitation"]:
        raise SystemExit("v12_mills inesperada")
    mills["limitation"] = "Marca por presença da hipótese na trilha de alguma regressora; o cenário sem_mills saiu na v17 e a marca fica."
    via = one(entries, lambda d: d["variable"] == "maturity_via_predecessor", "maturity_via_predecessor")
    via["definition"] = "A linha só completa as quatro formações anteriores utilizáveis contando as da antecessora (D1 e os pares de sucessão da v17)"
    year = one(entries, lambda d: d["variable"] == "formacao_2011", "formacao_2011")
    if year["limitation"].count("proposto como período principal") != 1:
        raise SystemExit("formacao_2011 inesperada")
    year["limitation"] = ("Não exclui. O período principal, desde 2012, é a amostra desde_2012 da estimação, o cenário sem_formacoes_2011 (sensibilidade.csv) e a amostra que abrir_no_gretl.inp "
                          "deixa ativa. O Fama-MacBeth já não usa as datas de 2011, com menos observações que o mínimo do corte transversal.")
    overrides = cfg["dictionary_overrides"]
    if "value_corrections" in overrides or "v15.3" not in overrides["ln_me"]["limitation"]:
        raise SystemExit("dictionary_overrides inesperado")
    overrides["bm"] = {"limitation": BM_LIMITATION}
    overrides["ln_me"]["limitation"] = overrides["ln_me"]["limitation"].replace("Conferida contra a composição",
                                                                                 "Mais 77 formações corrigidas por documento na v17 (data/research/ff3_capitalizacao_v17_20261030). Conferida contra a composição")
    overrides["value_corrections"] = {"limitation": "NA ou valor documentado (action=documented_value, FCO pela ponte em base única), com motivo e evidência (inputs.value_corrections); nada é imputado."}


def predecessors(cfg):
    old = cfg["maturity_predecessors"]
    if len(old) != 3:
        raise SystemExit(f"maturity_predecessors inesperado: {old}")
    new = json.loads(PAIRS.read_text("utf8"))["maturity_predecessors_se_alinhado"]["linhas"]
    if len(new) != 6 or {p["company_id"] for p in old} & {p["company_id"] for p in new}:
        raise SystemExit("pares de maturação inesperados")
    cfg["maturity_predecessors"] = old + new


def inputs(cfg):
    keep = {"comparability_alerts": "../data/audits/didatico_v16_20261028/alertas_comparabilidade_v16.csv", "value_corrections": "../data/audits/didatico_v16_20261028/correcoes_valor_v16.csv"}
    wrong = {k: cfg["inputs"][k] for k, v in keep.items() if cfg["inputs"][k] != v}
    if wrong:
        raise SystemExit(f"insumos da v16.2 inesperados: {wrong}")
    cfg["inputs"].update({"panel": rel(FORMATION_DIR / "resultado/painel_formacao.parquet"), "returns": rel(FORMATION_DIR / "resultado/retornos_formacao.parquet"),
                          "fallback_panel": rel(FORMATION_DIR / "resultado/demonstracoes_anteriores.parquet"), "lineage": rel(O / "metadados_v17.parquet"),
                          "row_flags": rel(O / "marcas_v17.csv"), "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"), "scale_panel": rel(PANEL),
                          "previous_sample": "../data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet",
                          "comparability_alerts": rel(O / "alertas_comparabilidade_v17.csv"), "value_corrections": rel(O / "correcoes_valor_v17.csv")})


def build(cfg):
    if cfg["output"] != "../data/exports/mestrado_didatico_v16_2_20261030" or cfg["method_version"] != "didactic-panel-16.2":
        raise SystemExit("configuração da v16.2 inesperada")
    inputs(cfg)
    update_features(cfg["features"], "features")
    sets(cfg)
    scenarios(cfg)
    flags(cfg)
    if "replaced_rows" in cfg["extra_row_scenarios"]:
        raise SystemExit("replaced_rows já existe")
    cfg["extra_row_scenarios"]["replaced_rows"] = [copy.deepcopy(GPA)]
    predecessors(cfg)
    dictionary(cfg)
    clash = set(cfg["export_columns"]) & set(NEW_EXPORTS)
    if clash or set(cfg["gretl_export"]["columns"]) & set(NEW_GRETL):
        raise SystemExit(f"exportação já tem as colunas novas: {clash}")
    cfg["export_columns"] += NEW_EXPORTS
    cfg["gretl_export"]["columns"].update(NEW_GRETL)
    cfg["gretl_restrictions_note"] = GRETL_NOTE
    if cfg["revenue_growth_period"] != {"small_base_annual_pct": 1.0} or cfg["quality_gate"] != {"require": True}:
        raise SystemExit("revenue_growth_period ou quality_gate inesperados")
    cfg["revenue_growth_period"]["review_starts"] = True
    cfg["formation_known_date"] = True
    cfg["quality_gate"].update(strict_checks=True, quantity_excursion=True, reference_capitalization="market_value_reference")
    cfg["method_version"] = METHOD
    cfg["output"] = OUTPUT
    cfg["flattened_from"] = {"configuration": SOURCE.name, "extends_chain": cfg.get("flattened_from", {}).get("extends_chain", []),
                             "previous_flattened_from": cfg.get("flattened_from", {}).get("configuration")}
    return cfg


def before_bridge(cfg):
    out = copy.deepcopy(cfg)
    out["inputs"]["value_corrections"] = rel(O / "correcoes_valor_v17_antes_ponte.csv")
    out["method_version"] = METHOD_BEFORE
    out["output"] = OUTPUT_BEFORE
    return out


def checks():
    trava = json.loads((FORMATION_DIR / "trava_formacao_v17.json").read_text("utf8"))
    if not trava.get("tudo_ok"):
        raise SystemExit("a trava da formação v17 não passou")
    manifest = json.loads((CAPITALIZATION / "manifest.json").read_text("utf8"))
    if manifest["linhas_alteradas"] != 77:
        raise SystemExit("capitalização v17 inesperada")
    schema = pl.read_parquet_schema(FORMATION_DIR / "resultado/painel_formacao.parquet")
    missing = [c for c in ("equity_controlling", "equity_noncontrolling", "market_value_reference") if c not in schema]
    if missing:
        raise SystemExit(f"colunas ausentes no painel da formação: {missing}")


def main():
    draft = sys.argv[sys.argv.index("--rascunho") + 1] if "--rascunho" in sys.argv else None
    cfg = build(json.loads(SOURCE.read_text("utf8")))
    before = before_bridge(cfg)
    if draft:
        folder = Path(draft)
        folder.mkdir(parents=True, exist_ok=True)
        target, target_before = folder / TARGET.name, folder / TARGET_BEFORE.name
    else:
        checks()
        missing = [k for k, p in cfg["inputs"].items() if isinstance(p, str) and not (EXAMPLES / p).resolve().exists()]
        if missing:
            raise SystemExit(f"insumos ausentes: {missing}")
        target, target_before = TARGET, TARGET_BEFORE
    target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    target_before.write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"principal": str(target), "antes_da_ponte": str(target_before), "cenarios_config": len(cfg["sensitivity_scenarios"]), "scenario_flags": len(cfg["scenario_flags"]),
                      "marcas_qualidade": len(cfg["quality_flags"]["flags"]), "features": len(cfg["features"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
