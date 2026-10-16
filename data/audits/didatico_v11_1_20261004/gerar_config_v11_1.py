"""Gera a configuração da base didática v11.1 a partir da v11, com as mudanças explícitas da revisão v11.1.

Executar da raiz: python data/audits/didatico_v11_1_20261004/gerar_config_v11_1.py
Saída: examples/prepare_didactic_panel_v11_1.json. Mudanças (o resto é idêntico à v11; plano na resposta à auditoria independente de
04/10/2026, registrado em data/audits/revisao_v11_1_20261004/LEIA_ME.md):
- insumos: formação v11.1 (sucessões de código do E19 na liquidez e correções de retorno v11.1), alertas de janela e de
  comparabilidade v11.1 e marcas por linha das hipóteses contábeis (inputs.row_flags);
- cenários novos: sem_individual_presumido e sem_ttm_trimestres_aceitos (marcas por linha); sem_subscricoes_incertas passa a
  contar também as janelas do E17c;
- Gretl: os valores originais não admissíveis das regressoras ficam NA no base_gretl (gretl_export.inadmissible_originals_as_na);
  base_principal os mantém com a marca <regressora>_admissible;
- sobreposições: pontas compartilhadas separadas das sobreposições estritas (overlap_report = split).
A linhagem (metadados_v11.parquet), os documentos, o universo e as correções de valor são os da v11: o painel contábil não muda.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
V11 = ROOT / "examples/prepare_didactic_panel_v11.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v11_1.json"
FORMATION = "../data/audits/formacao_v11_1_20261004/resultado"
REV = "../data/audits/revisao_v11_1_20261004"
ROW_FLAGS = [("individual_presumido", "sem_individual_presumido",
              "Sem as linhas em que alguma regressora usa o individual por ausência de consolidado no inventário (ausência de controladas presumida)",
              "Alguma regressora usa o individual porque o inventário não tem consolidado: ausência de controladas presumida (hipótese declarada)"),
             ("ttm_trimestres_aceitos", "sem_ttm_trimestres_aceitos",
              "Sem as linhas em que o lucro TTM do ROA soma quatro trimestres aceitos de cortes ou versões diferentes",
              "O lucro TTM do ROA soma quatro trimestres aceitos de cortes ou versões diferentes (rota sum_four_accepted_observation_quarters)"),
             ("individual_documentado", None, None,
              "O individual é equivalente ao consolidado por documento (regra documented_consolidated_absence da v11)")]


def main():
    cfg = json.loads(V11.read_text("utf8"))
    v = json.loads(V11.read_text("utf8"))
    v["method_version"] = "didactic-panel-11.1-auditoria-independente"
    v["output"] = "../data/exports/mestrado_didatico_v11_1_20261004"
    v["inputs"] |= {"panel": f"{FORMATION}/painel_formacao.parquet", "returns": f"{FORMATION}/retornos_formacao.parquet",
                    "fallback_panel": f"{FORMATION}/demonstracoes_anteriores.parquet",
                    "window_alerts": f"{REV}/alertas/alertas_janela_v11_1.parquet",
                    "comparability_alerts": f"{REV}/alertas/alertas_comparabilidade_v11_1.csv",
                    "row_flags": f"{REV}/hipoteses/marcas_hipoteses_v11_1.csv",
                    "previous_sample": "../data/exports/mestrado_didatico_v11_20261004/base_principal.parquet"}
    flags = [f for f in v["scenario_flags"] if f[0] != "sem_subscricoes_incertas"]
    flags.append(["sem_subscricoes_incertas", "subscricao_banda_maior_1pp",
                  "Sem as janelas de subscrição reconstruídas (E10 e E17c) em que um tique do direito pesa mais de 1 pp"])
    flags += [[label, column, text] for column, label, text, _ in ROW_FLAGS if label]
    v["scenario_flags"] = flags
    v["gretl_export"] = {**v["gretl_export"], "inadmissible_originals_as_na": True}
    v["overlap_report"] = "split"
    dictionary = {d["variable"]: d for d in v["dictionary"]}
    for column, label, _, definition in ROW_FLAGS:
        dictionary[column] = {"variable": column, "definition": definition, "unit": "booleano", "formula": "",
                              "limitation": f"Marca por linha (inputs.row_flags); não exclui." + (f" Cenário {label}." if label else " Sem cenário.")}
    dictionary["subscricao_banda_maior_1pp"] = {**dictionary["subscricao_banda_maior_1pp"], "limitation": "Temas E10 e E17c; cenário sem_subscricoes_incertas."}
    v["dictionary"] = list(dictionary.values())
    TARGET.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", TARGET.relative_to(ROOT), "chaves alteradas:", sorted(k for k in v if v[k] != cfg.get(k)))


if __name__ == "__main__":
    main()
