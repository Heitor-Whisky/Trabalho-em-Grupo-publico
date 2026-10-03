"""Gera examples/prepare_didactic_panel_v8.json a partir da configuração v7, com as mudanças explícitas da v8.

Executar da raiz: python data/audits/didatico_v8_20261002/gerar_config_v8.py
Mudanças (todas listadas aqui; o resto é idêntico à v7):
- insumos: formação v8 (painel v10f com o ITR 2026, séries B3 para papéis sem Yahoo, CDI) e linhagem v10f;
- referências até 2026-06-30 (o painel passa a ter os ITR de 2026);
- retornos alternativos: CDI na janela (risk_free_pct) e retorno em excesso ao CDI (excess_rf_pct, winsorizado);
- fonte do preço por linha (price_source) nas exportações e cenário sem os retornos da série B3;
- dicionário: entradas novas e textos que mencionavam só o Yahoo.
"""
import copy
import json
from pathlib import Path

ROOT = Path.cwd()
V7 = ROOT / "examples/prepare_didactic_panel_v7.json"
OUT = ROOT / "examples/prepare_didactic_panel_v8.json"
B3 = "b3_cotahist_total_return"


def main():
    cfg = json.loads(V7.read_text("utf8"))
    v8 = copy.deepcopy(cfg)
    v8["method_version"] = "didactic-panel-8-v10f-itr2026-b3-total-return-cdi"
    v8["output"] = "../data/exports/mestrado_didatico_v8_20261002"
    v8["inputs"] |= {"panel": "../data/audits/formacao_v8_20261002/resultado/painel_formacao.parquet",
                     "returns": "../data/audits/formacao_v8_20261002/resultado/retornos_formacao.parquet",
                     "lineage": "../data/audits/didatico_v8_20261002/metadados_v10f.parquet",
                     "previous_sample": "../data/exports/mestrado_didatico_v7_20261002/base_principal.parquet"}
    v8["reference_end"] = "2026-06-30"
    v8["alternative_returns"] = cfg["alternative_returns"] + [{"name": "risk_free_pct", "column": "risk_free_return"},
                                                              {"name": "excess_rf_pct", "column": "excess_rf_return"}]
    v8["winsorization"]["columns"] = cfg["winsorization"]["columns"] + ["excess_rf_pct"]
    v8["export_columns"] = cfg["export_columns"] + ["price_source"]
    v8["sensitivity_scenarios"] = cfg["sensitivity_scenarios"] + [
        ["sem_retornos_b3", {"exclusion_flags": [{"column": "entry_price_source_3m", "values": [B3], "code": "b3_sourced_return",
                                                  "explanation": "Retorno da série de retorno total da B3 (papel sem série no Yahoo)"}]}]]
    v8["gretl_export"]["columns"] |= {"price_source": "price_source", "risk_free_pct": "cdi3m_pct", "excess_rf_pct": "exccdi3m_pct",
                                      "excess_rf_pct_winsor": "exccdi3m_w", "excess_rf_pct_winsor_w25": "exccdi3m_w25"}
    dictionary = {d["variable"]: d for d in v8["dictionary"]}
    updates = {
        "entry_adjusted_close": {"definition": "Fechamento ajustado usado na entrada (Yahoo ou série de retorno total da B3; ver price_source)"},
        "exit_adjusted_close": {"definition": "Fechamento ajustado usado na saída (Yahoo ou série de retorno total da B3; ver price_source)"},
        "provider_symbol": {"definition": "Símbolo da série de preços: <ticker>.SA no Yahoo ou <ticker>.B3 na série da B3"},
        "share_class": {"limitation": "Regra: ON quando tem série (Yahoo ou, sem Yahoo, B3) e passa na liquidez; senão PN; Unit por último."},
        "presence": {"definition": "Fração dos pregões do ano anterior à formação com volume positivo na série do papel (Yahoo ou B3)",
                     "limitation": "Volume em quantidade de papéis; na série da B3, quantidade negociada da COTAHIST."},
        "mean_daily_volume": {"formula": "média de fechamento × volume da série do papel",
                              "limitation": "No Yahoo não é o volume financeiro oficial; na série da B3 é o da COTAHIST."},
        "endpoints_observed": {"definition": "Volume positivo na série do papel nos dois extremos da janela"},
        "selection_reason": {"limitation": "on_selected, pn_fallback, unit_fallback; nas linhas excluídas: below_threshold, history_incomplete, "
                                           "no_yahoo_series (sem série no Yahoo nem na B3), no_listed_candidate."},
        "beyond_panel_reference_horizon": {"limitation": "Com o ITR 2026 no painel (v10f), nenhuma data de formação até 30/06/2026 fica além do horizonte."},
    }
    for variable, change in updates.items():
        dictionary[variable] |= change
    additions = [
        {"variable": "price_source", "definition": "Fonte do preço da janela de retorno", "unit": "categoria", "formula": "",
         "limitation": "yahoo_chart_adjusted_close ou b3_cotahist_total_return (papéis sem série no Yahoo, quase todos de empresas que saíram da bolsa)."},
        {"variable": "risk_free_pct", "definition": "CDI acumulado na janela de retorno", "unit": "pontos percentuais",
         "formula": "100 × (∏(1 + CDI diário) − 1), taxas datadas da entrada até a véspera da saída",
         "limitation": "Série SGS 12 do Banco Central."},
        {"variable": "excess_rf_pct", "definition": "Retorno em excesso ao CDI", "unit": "pontos percentuais", "formula": "return_future_pct − risk_free_pct",
         "limitation": "Alternativa à dependente oficial (retorno bruto)."},
    ]
    v8["dictionary"] = list(dictionary.values()) + [a for a in additions if a["variable"] not in dictionary]
    OUT.write_text(json.dumps(v8, ensure_ascii=False, indent=2), encoding="utf8")
    changed = sorted(k for k in v8 if v8[k] != cfg.get(k))
    print("ok", OUT.relative_to(ROOT), "chaves alteradas:", changed)


if __name__ == "__main__":
    main()
