"""Gera a configuração da base didática v11.2 a partir da v11.1, com as mudanças explícitas da revisão v11.2.

Executar da raiz: python data/audits/didatico_v11_2_20261005/gerar_config_v11_2.py
Saída: examples/prepare_didactic_panel_v11_2.json. Mudanças (o resto é idêntico à v11.1):
- insumos: formação v11.2 (Smiles S.A., conversões PN em ON e correções v11.2), painel contábil v11.2 (via formação), linhagem e documentos
  v11.2, universo e referência v11.2 (round16), alertas de janela e de comparabilidade v11.2 e marcas por linha v11.2;
- companhia nova: a Smiles S.A. original (company_flags new_v11_2; cenário sem_novas_v11_2);
- cenários novos: sem_continuidade_sem_ponte (hipótese de continuidade contábil entre documentos sem ponte, só sensibilidade) e
  sem_janela_apos_cancelamento (a janela da Smiles de 30/06/2017); os de v11.1 continuam;
- Gretl: restrições prontas também para o mínimo de observações contado na amostra comum (minimum_observation_scenarios.gretl_common) e
  nota de que os filtros diretos não refazem a maturação (gretl_restrictions_note);
- sobreposições, NA dos originais inadmissíveis e demais chaves da v11.1 continuam.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
V111 = ROOT / "examples/prepare_didactic_panel_v11_1.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v11_2.json"
FORMATION = "../data/audits/formacao_v11_2_20261005/resultado"
REV = "../data/audits/revisao_v11_2_20261005"
NOTE = ["Os filtros abaixo (smpl ... --restrict) só retiram as linhas marcadas: não refazem a maturação (quatro observações anteriores).",
        "Os cenários de sensibilidade.csv refazem a maturação e por isso têm menos linhas: sem_individual_presumido 8.625 no filtro e 8.593 no cenário (v11.1),",
        "sem_ttm_trimestres_aceitos 8.775 e 8.716, sem_quebra_comparabilidade 8.939 e 8.864 (valores da v11.1; os da v11.2 estão em sensibilidade.csv).",
        "Mínimo de 20 na amostra comum: minimo_20_obs_principal_na_comum conta o mínimo na principal e recorta a comum; minimo_20_obs_comum conta dentro da comum."]
FLAGS = [["sem_continuidade_sem_ponte", "continuidade_sem_ponte",
          "Sem as linhas cujo lucro TTM depende da hipótese de continuidade contábil entre documentos sem ponte (hipótese de toda série TTM; só sensibilidade)"],
         ["sem_janela_apos_cancelamento", "janela_apos_cancelamento_registro",
          "Sem a janela de retorno que começa depois do cancelamento do registro do emissor (Smiles S.A., 30/06/2017)"]]
DICTIONARY = [("continuidade_sem_ponte", "O lucro TTM do ROA depende da hipótese de continuidade contábil entre documentos sem ponte",
               "Marca por linha (inputs.row_flags); não exclui. Cenário sem_continuidade_sem_ponte."),
              ("janela_apos_cancelamento_registro", "A janela de retorno começa depois do cancelamento do registro do emissor na CVM, com o papel ainda negociado",
               "Marca por linha (inputs.row_flags); não exclui. Só a Smiles S.A. em 30/06/2017. Cenário sem_janela_apos_cancelamento."),
              ("new_v11_2", "Companhia nova na v11.2 (Smiles S.A. original, CVM 023140)", "Cenário sem_novas_v11_2.")]


def main():
    cfg = json.loads(V111.read_text("utf8"))
    v = json.loads(V111.read_text("utf8"))
    v["method_version"] = "didactic-panel-11.2-revisao-final"
    v["output"] = "../data/exports/mestrado_didatico_v11_2_20261005"
    v["inputs"] |= {"panel": f"{FORMATION}/painel_formacao.parquet", "returns": f"{FORMATION}/retornos_formacao.parquet",
                    "fallback_panel": f"{FORMATION}/demonstracoes_anteriores.parquet", "lineage": "../data/audits/didatico_v11_2_20261005/metadados_v11_2.parquet",
                    "documents": "../data/audits/v11_2_20261005/documents_v11_2.parquet", "universe": "../data/research/round16/universo_v11_2.parquet",
                    "registry": "../data/research/round16/companies_reference_v11_2.parquet",
                    "window_alerts": f"{REV}/alertas/alertas_janela_v11_2.parquet", "comparability_alerts": f"{REV}/alertas/alertas_comparabilidade_v11_2.csv",
                    "row_flags": f"{REV}/hipoteses/marcas_hipoteses_v11_2.csv", "previous_sample": "../data/exports/mestrado_didatico_v11_1_20261004/base_principal.parquet"}
    v["company_flags"] = v["company_flags"] + [{"name": "new_v11_2", "column": "new_v11_2", "gretl": "new_v11_2", "scenario": "sem_novas_v11_2",
                                                "explanation": "Companhia nova na v11.2 (Smiles S.A. original, CVM 023140)"}]
    v["scenario_flags"] = v["scenario_flags"] + FLAGS
    v["minimum_observation_scenarios"] = {**v["minimum_observation_scenarios"], "gretl_common": True}
    v["gretl_restrictions_note"] = NOTE
    dictionary = {d["variable"]: d for d in v["dictionary"]}
    for name, definition, limitation in DICTIONARY:
        dictionary[name] = {"variable": name, "definition": definition, "unit": "booleano", "formula": "", "limitation": limitation}
    v["dictionary"] = list(dictionary.values())
    TARGET.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", TARGET.relative_to(ROOT), "chaves alteradas:", sorted(k for k in v if v[k] != cfg.get(k)))


if __name__ == "__main__":
    main()
