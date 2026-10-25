"""Gera a configuração da base v15: examples/prepare_didactic_panel_v15.json (herda da v14.1).

Executar da raiz, depois da formação v15, de preparar_metadados_v15.py e de montar_marcas_v15.py:
    python data/audits/didatico_v15_20261025/gerar_config_v15.py
Origem: o plano v15 de 24/10/2026 e as decisões do pesquisador (a base v15 é a amostra principal; o cenário dos critérios anteriores e o
seletor de amostra da interface saem). As regras de seleção da principal são as da v14.1. Muda:
- insumos: formação v15 (sobre o painel v15), metadados de linhagem v15, painel de escala v15, base anterior v14.1, marcas v15 e
  documentos do painel v15 (data/audits/v15_20261024/documents_v15.parquet, o do release-panel v15; até a v14.1 a herança era a tabela da v12);
- sai o cenário criterios_anteriores (a lista de cenários é reescrita sem ele: listas não se fundem no extends). As chaves do patch dele
  (minimum_prior_usable_quarters 4, minimum_presence 0,95 e exclusion_flags liquidez_flexivel e ativo_anterior_individual) só existiam
  dentro desse cenário e na configuração da entrega conjunta, que não é gerada; a principal herda minimum_presence 0,9 e nenhuma
  maturação da v14. As marcas liquidez_flexivel e ativo_anterior_individual continuam, com os seus cenários (liquidez_v13 e
  sem_ativo_anterior_individual);
- marca e cenário novos: capitalizacao_quantidade_documental (Azul 2018-03 e 2026-03, quantidade de ações de documento da CVM fora do
  acervo do FF3), cenário sem_capitalizacao_quantidade_documental;
- regra B3 (decisão do pesquisador de 25/10/2026): inputs.scope_equivalence = equivalencia_escopo_b3.csv (gerado por
  equivalencia_escopo_b3.py antes deste script); a regressora que soma trimestres de escopos diferentes provados iguais deixa de ser
  excluída por mixed_scope_feature, com a marca escopo_equivalente_b3 e o cenário sem_escopo_equivalente_b3.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v14_1.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v15.json"
F = ROOT / "data/audits/formacao_v15_20261024"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
RETIRED = {"criterios_anteriores"}
FLAGS = [["sem_capitalizacao_quantidade_documental", "capitalizacao_quantidade_documental",
          "Sem as linhas cujo valor de mercado usa quantidade de ações de documento da CVM fora do acervo do FF3 (Azul 2018-03 e 2026-03; v15)"],
         ["sem_escopo_equivalente_b3", "escopo_equivalente_b3",
          "Sem as linhas em que alguma regressora soma trimestres de escopos diferentes provados iguais (regra B3 da v15)"]]
NEW_DICTIONARY = {
    "capitalizacao_quantidade_documental": (
        "Valor de mercado com quantidade de ações de documento da CVM fora do acervo do FF3 (DFP 72141 em 2018-03; atas IPE "
        "1003825/1019989 em 2026-03; v15)", "booleano",
        "Curadoria azul_lnme aprovada em 24/10/2026 (data/research/ff3_capitalizacao_v15_20261024): documentos entregues antes da data do "
        "valor de mercado. Em 2018-03 vale também a razão de direitos econômicos (capitalizacao_direitos_economicos). Afeta ln_me e B/M. "
        "Cenário sem_capitalizacao_quantidade_documental."),
}
GRETL = {"capitalizacao_quantidade_documental": "cap_qtd_doc"}


def main():
    base = load_config_file(BASE)
    if set(NEW_DICTIONARY) & {e["variable"] for e in base["dictionary"]}:
        raise SystemExit(f"entradas do dicionário já existentes: {set(NEW_DICTIONARY)}")
    scenarios = [s for s in base["sensitivity_scenarios"] if s[0] not in RETIRED]
    if len(scenarios) != len(base["sensitivity_scenarios"]) - len(RETIRED):
        raise SystemExit("cenário retirado ausente da v14.1")
    entries = list(base["dictionary"]) + [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v])
                                          for v, (d, u, l) in NEW_DICTIONARY.items()]
    cfg = {
        "extends": "prepare_didactic_panel_v14_1.json",
        "method_version": "didactic-panel-15",
        "output": "../data/exports/mestrado_didatico_v15_20261025",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "lineage": rel(O / "metadados_v15.parquet"),
            "scale_panel": rel(ROOT / "data/exports/v15_20261024/painel_fundamentos.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet",
            "row_flags": rel(O / "marcas_v15.csv"),
            # documents of the v15 panel (the one of its release-panel): the v12 table plus the RAD versions and the DFP 2026 (4.192
            # documents), identical to it in the 19.530 common keys; the growth period of an observation on a RAD version needs its row
            "documents": rel(ROOT / "data/audits/v15_20261024/documents_v15.parquet"),
            # B3: mixed-scope variables proven equivalent (equivalencia_escopo_b3.py), counted as consolidated in the mixed-scope test
            "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"),
        },
        "scenario_flags": base["scenario_flags"] + FLAGS,
        "sensitivity_scenarios": scenarios,
        "export_columns": list(dict.fromkeys(base["export_columns"] + list(NEW_DICTIONARY))),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT)), "cenarios_retirados": sorted(RETIRED),
                      "cenarios_novos": [f[0] for f in FLAGS], "cenarios": len(scenarios)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
