"""Gera as configurações da base v14.1: examples/prepare_didactic_panel_v14_1.json (principal, herda da v14) e
examples/prepare_didactic_panel_v14_1_criterios_anteriores.json (o cenário conjunto da auditoria como entrega própria).

Executar da raiz, depois da formação v14.1, de preparar_metadados_v14_1.py e de montar_marcas_v14_1.py:
    python data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py
Origem: a auditoria independente da v14 e as decisões do pesquisador de 19/10/2026 (a v14 continua principal; o cenário conjunto entra
como robustez completa; regra uniforme da Sinqia). As regras de seleção da principal não mudam. Muda:
- insumos: formação v14.1 (sobre o painel v14.1), metadados de linhagem v14.1, painel de escala v14.1, base anterior v14, marcas v14.1;
- marcas e cenários novos:
  - capitalizacao_unit (52 linhas na v14) e capitalizacao_unit_alupar, com os cenários sem_capitalizacao_unit e
    sem_capitalizacao_unit_alupar;
  - criterios_anteriores: maturação de 4 formações elegíveis anteriores, presença de 0,95 e um ano de listagem (sem o nível flexível)
    e sem o ativo anterior individual. A maturação é recontada só com as linhas que passam nessas regras (as marcas entram antes da
    contagem), como na auditoria; as correções da v14 e da v14.1 ficam;
  - sem_formacoes_2011: sem as formações de 2011 (referências até 30/09/2011; 5 linhas na v14);
  - mínimo ex post de 8 observações por companhia (descritivo, ao lado dos de 16 e 20);
- dicionário: full_history, presence, occurrence_start e as marcas de liquidez com a redação da regra conferida no código (presença de
  pelo menos 90% e pelo menos 182 dias de listagem, só quando nenhum papel passa na regra principal).
A configuração do cenário conjunto é a principal com o mesmo patch e saída própria: limites de winsorização, conjuntos e Gretl
calculados na população do cenário.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v14.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v14_1.json"
JOINT = ROOT / "examples/prepare_didactic_panel_v14_1_criterios_anteriores.json"
F = ROOT / "data/audits/formacao_v14_1_20261019"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
LIQ = ("presença de pelo menos 90% e pelo menos 182 dias de listagem, só quando nenhum papel da companhia passa na regra principal "
       "(presença de 95% e um ano)")
JOINT_PATCH = {"minimum_prior_usable_quarters": 4, "minimum_presence": 0.95, "exclusion_flags": [
    {"code": "liquidez_flexivel", "column": "liquidez_flexivel", "explanation": "Papel escolhido pelo nível flexível da liquidez (fora da regra da v13)"},
    {"code": "ativo_anterior_individual", "column": "ativo_anterior_individual",
     "explanation": "Ativo médio com o saldo individual do ano anterior (hipótese de escopo da v14)"}]}
FLAGS = [["sem_capitalizacao_unit", "capitalizacao_unit",
          "Sem as linhas cujo valor de mercado usa o preço da unit dividido pelas ações da unit (Santos Brasil, Taesa, Alupar, Somos; v14.1)"],
         ["sem_capitalizacao_unit_alupar", "capitalizacao_unit_alupar",
          "Sem as linhas da Alupar com valor de mercado pela unit (convenção cerca de 10% abaixo do valor das classes; v14.1)"]]
NEW_DICTIONARY = {
    "capitalizacao_unit": ("Valor de mercado pela unit: preço de cada ação = preço da unit / ações por unit (v14.1)", "booleano",
                           "Hipótese econômica nos meses em que só a unit negocia (Santos Brasil, Taesa, Alupar, Somos); afeta ln_me e B/M. "
                           "Cenário sem_capitalizacao_unit."),
    "capitalizacao_unit_alupar": ("Alupar com valor de mercado pela unit (v14.1)", "booleano",
                                  "Pela convenção, cerca de 10% abaixo do valor implícito nas classes (ON ~18% acima de unit/3, PN ~9% abaixo): "
                                  "ln_me ~0,10 menor e B/M ~11% maior. Cenário sem_capitalizacao_unit_alupar."),
}
GRETL = {"capitalizacao_unit": "cap_unit", "capitalizacao_unit_alupar": "cap_unit_alupar"}
REWRITE = {
    "full_history": dict(definition="Histórico de listagem suficiente para o nível de liquidez que escolheu o papel", unit="booleano",
                         limitation="No nível principal, o papel está listado desde o início da janela de um ano. No nível flexível (liquidez_flexivel), "
                                    "basta ter ao menos 182 dias de listagem: verdadeiro não significa 12 meses completos. Exigido na amostra."),
    "presence": dict(definition="Fração dos pregões da janela de liquidez com volume positivo na série do papel (Yahoo ou B3)",
                     limitation="Janela de um ano antes da formação, recortada ao período em que o papel está listado. Volume em quantidade de "
                                "papéis; na série da B3, quantidade negociada da COTAHIST. Mínimo de 95% (nível principal) ou 90% (nível flexível)."),
    "occurrence_start": dict(definition="Início efetivo do papel escolhido na janela de liquidez (início da listagem, ou primeira barra da fonte "
                                        "quando a listagem é anterior ao início da série)",
                             limitation="dias de listagem na formação = formation_date - occurrence_start."),
    "liquidez_flexivel": dict(limitation="Nenhum papel da companhia passava na regra da v13 (presença de 95% e um ano); este passa com " + LIQ.split(", só")[0] + "."),
    "historico_menor_que_um_ano": dict(limitation="Entra pelo nível flexível: " + LIQ + "; a presença é medida na janela que o papel tem."),
    "prior_eligible_formations": dict(limitation="Conhecida na formação; com a antecessora documentada (maturity_predecessors). É o histórico "
                                                 "disponível na formação, diferente do tempo de listagem (occurrence_start) e das observações "
                                                 "finais da companhia (company_rows_main, ex post)."),
}
# entries without a definition in the inherited dictionary (v14.1 writes them)
CREATE = {"company_rows_main": dict(definition="Observações da companhia na amostra principal inteira", formula="", unit="contagem",
                                    limitation="Contagem ex post (no fim da amostra): descreve o painel, não seleciona linhas.")}


def main():
    base = load_config_file(BASE)
    entries = []
    for e in base["dictionary"]:
        entries.append({**e, **REWRITE.get(e["variable"], {})})
    missing = set(REWRITE) - {e["variable"] for e in entries}
    if missing or set(CREATE) & {e["variable"] for e in entries}:
        raise SystemExit(f"entradas do dicionário ausentes ({missing}) ou já existentes ({set(CREATE)})")
    entries += [dict(variable=v, **d) for v, d in CREATE.items()]
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v]) for v, (d, u, l) in NEW_DICTIONARY.items()]
    scenarios = list(base["sensitivity_scenarios"]) + [
        ["criterios_anteriores", JOINT_PATCH],
        ["sem_formacoes_2011", {"reference_start": "2011-10-01"}]]
    minimum = dict(base["minimum_observation_scenarios"], thresholds=[20, 16, 8])
    cfg = {
        "extends": "prepare_didactic_panel_v14.json",
        "method_version": "didactic-panel-14.1",
        "output": "../data/exports/mestrado_didatico_v14_1_20261019",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "lineage": rel(O / "metadados_v14_1.parquet"),
            "scale_panel": rel(ROOT / "data/exports/v14_1_20261019/painel_fundamentos.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v14_20261019/base_principal.parquet",
            "row_flags": rel(O / "marcas_v14_1.csv"),
        },
        "scenario_flags": base["scenario_flags"] + FLAGS,
        "sensitivity_scenarios": scenarios,
        "minimum_observation_scenarios": minimum,
        "export_columns": list(dict.fromkeys(base["export_columns"] + list(NEW_DICTIONARY))),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    joint = {"extends": TARGET.name, "method_version": "didactic-panel-14.1-criterios-anteriores",
             "output": "../data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019", **JOINT_PATCH,
             "sensitivity_scenarios": [s for s in scenarios if s[0] in ("main", "sem_formacoes_2011")],
             # the marks the scenario already excludes would repeat an exclusion code (and change nothing)
             "scenario_flags": [f for f in cfg["scenario_flags"] if f[1] not in {"liquidez_flexivel", "ativo_anterior_individual", "historico_menor_que_um_ano"}]}
    JOINT.write_text(json.dumps(joint, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT)), "conjunto": str(JOINT.relative_to(ROOT)),
                      "cenarios_novos": [s[0] for s in scenarios[-2:]] + [f[0] for f in FLAGS]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
