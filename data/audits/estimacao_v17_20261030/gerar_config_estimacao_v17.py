"""Configurações da estimação v17, a partir de examples/estimate_v16_2.json e de docs/pesquisa/ESPECIFICACAO_V17.md.

Executar da raiz: python data/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py
e depois: python -m marketdata estimate examples/estimate_v17.json
Saídas:
- examples/estimate_v17.json, a principal: dependente bruta ao lado da winsorizada; mercado com ln_bm e um só tamanho; mercado_anterior como robustez obrigatória; família de 8
  testes com Holm e Benjamini-Hochberg; treino por formation_known_date; R² transversal; variantes de limites no conjunto, macrossetor × data, efeitos fixos sem tamanho e GPA a
  +39,27%; amostras novas por marca. bm_com_pl_negativo, convencao_ff3 e limiares leem B/M em nível, então rodam em mercado_anterior (variants_set), com o PL total;
- examples/estimate_v17_especificacao_antiga.json: a especificação da v16.2 sobre a base v17, só para decompor efeito de dados e de especificação. Não troca a principal;
- examples/estimate_v17_fco_antes_ponte.json: a principal sobre a base com os valores antigos do FCO, a robustez sem_cfo_ponte da regra dos três níveis.
"""
import copy
import json
from pathlib import Path

ROOT = Path.cwd()
SOURCE = ROOT / "examples/estimate_v16_2.json"
BASE = "../data/exports/mestrado_didatico_v17_20261030"
BASE_BEFORE = "../data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030"
OUT = "../data/audits/estimacao_v17_20261030/"
FORMATION = "../data/audits/formacao_v17_20261030/"
SINCE = "desde_2012"
RAW = {"bruto": "return_future_pct"}
SIZE = ["ln_assets", "ln_me"]
NEW_SAMPLES = {"sem_cfo_ponte": "cfo_ponte_substituida", "sem_ttm_rotas_divergentes": "ttm_rotas_divergentes", "sem_capitalizacao_v17": "capitalizacao_v17_corrigida",
               "sem_sucessao_v17": "sucessao_v17", "sem_quebra_comparabilidade": "quebra_comparabilidade", "sem_primeira_versao_ausente": "primeira_versao_ausente",
               "sem_transicao_ifrs16": "transicao_ifrs16"}
GPA = {"rows": [{"company_id": "BR_CVM_014826", "formation_date": "2020-12-31", "return_pct": 39.27}], "samples": [SINCE]}
MODELS = ["mqo_efeito_data", "fama_macbeth"]
FAMILY = [{"conjunto": s, "modelo": m, "variavel": v} for s, v in (("ampliado", "roa_pct_winsor"), ("ampliado", "cfo_assets_pct_winsor"), ("mercado", "mom_pct_winsor"), ("mercado", "ln_bm_winsor"))
          for m in MODELS]


def write(name, cfg):
    target = ROOT / "examples" / name
    target.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return target.relative_to(ROOT).as_posix()


def main_config(old):
    cfg = copy.deepcopy(old)
    cfg["flattened_from"] = {"descricao": "Estimação v17 (docs/pesquisa/ESPECIFICACAO_V17.md), a partir da v16.2.", "configuracao": SOURCE.name, "scripts": old["flattened_from"]["scripts"]}
    cfg["base"], cfg["output"] = BASE, OUT + "v17"
    grid = cfg["grid"]
    grid["samples"] |= NEW_SAMPLES
    dependent = {"retorno": grid["dependent"]["retorno"], **RAW, **{k: v for k, v in grid["dependent"].items() if k != "retorno"}}
    grid["dependent"] = cfg["same_sample"]["dependent"] = dependent
    previous = list(grid["sets"]["mercado"])
    if "bm_winsor" not in previous or "ln_assets" not in previous:
        raise SystemExit(f"conjunto mercado inesperado: {previous}")
    grid["sets"]["mercado_anterior"] = ["bm_pl_total_winsor" if c == "bm_winsor" else c for c in previous]
    grid["sets"]["mercado"] = ["ln_bm_winsor" if c == "bm_winsor" else c for c in previous if c != "ln_assets"]
    grid |= {"complete_columns": {"mercado_anterior": "complete_mercado_anterior"}, "known_date_column": "formation_known_date", "limits_population": "formation_eligible",
             "cross_section_r2": True, "variants_set": "mercado_anterior", "variants_bm": "bm_pl_total_winsor", "equity_column": "equity_total"}
    v = grid["variants"]
    v["limiares"] = {"limiar_3pp": FORMATION + "variantes/limiar_3pp/resultado/painel_formacao.parquet", "limiar_5pp_recalculado": FORMATION + "resultado/painel_formacao.parquet",
                     "limiar_10pp": FORMATION + "variantes/limiar_10pp/resultado/painel_formacao.parquet"}
    v |= {"limites_no_conjunto": {"sets": ["ampliado", "mercado", "mercado_anterior"], "samples": [SINCE]},
          "macrossetor_data": {"column": "macrossetor_fca_na_data", "sets": ["ampliado", "mercado"], "samples": [SINCE]},
          "efeitos_fixos_sem_tamanho": {"size": SIZE, "sets": ["basico", "ampliado", "mercado", "mercado_anterior"], "samples": [SINCE]},
          "retorno_alternativo": {"gpa_39_27": GPA}}
    cfg["same_sample"]["cw_date_mean"] = True
    cfg["analyses"]["sets"] = ["basico", "ampliado", "mercado", "mercado_anterior"]
    cfg["analyses"] |= {"multiple_testing": {"family": FAMILY}, "two_way_magnitude": True, "cross_section_r2": True, "raw_long_short": True, "company_bootstrap": True, "past_mean": {"minimum": 8}}
    return cfg


def old_specification(old):
    """The v16.2 grid on the v17 base: B/M in levels with total equity and two sizes, the rows of complete_mercado_anterior; no variant and no analysis."""
    cfg = copy.deepcopy(old)
    cfg["flattened_from"] = {"descricao": "Especificação da v16.2 sobre a base v17, para a decomposição: não troca a especificação principal.", "configuracao": SOURCE.name}
    cfg["base"], cfg["output"], cfg["stages"] = BASE, OUT + "especificacao_antiga", ["grade"]
    grid = cfg["grid"]
    grid["samples"] = {k: grid["samples"][k] for k in ("completa", SINCE)}
    grid["sets"]["mercado"] = ["bm_pl_total_winsor" if c == "bm_winsor" else c for c in grid["sets"]["mercado"]]
    grid |= {"complete_columns": {"mercado": "complete_mercado_anterior"}, "w25": False, "variants": {}}
    return cfg


def before_bridge(main):
    """The main sets and dependents on the base with the old FCO values."""
    cfg = copy.deepcopy(main)
    cfg["flattened_from"] = {"descricao": "Robustez sem_cfo_ponte: a especificação principal da v17 sobre a base com os valores antigos do FCO.", "configuracao": "estimate_v17.json"}
    cfg["base"], cfg["output"], cfg["stages"] = BASE_BEFORE, OUT + "fco_antes_ponte", ["grade"]
    grid = cfg["grid"]
    grid["samples"] = {k: grid["samples"][k] for k in ("completa", SINCE)}
    grid |= {"w25": False, "variants": {}}
    return cfg


def main():
    old = json.loads(SOURCE.read_text("utf8"))
    cfg = main_config(old)
    missing = [p for p in cfg["grid"]["variants"]["limiares"].values() if not (ROOT / "examples" / p).resolve().exists()]
    if missing or not (ROOT / "docs/pesquisa/ESPECIFICACAO_V17.md").exists():
        raise SystemExit(f"insumos ausentes: {missing}")
    print(json.dumps({"principal": write("estimate_v17.json", cfg), "antiga": write("estimate_v17_especificacao_antiga.json", old_specification(old)),
                      "fco": write("estimate_v17_fco_antes_ponte.json", before_bridge(cfg)), "amostras": len(cfg["grid"]["samples"]), "familia": len(FAMILY)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
