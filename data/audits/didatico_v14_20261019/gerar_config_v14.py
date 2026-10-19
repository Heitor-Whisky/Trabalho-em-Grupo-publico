"""Gera a configuração da base v14: examples/prepare_didactic_panel_v14.json, herdando da v13 ("extends").

Executar da raiz, depois da formação v14, de preparar_metadados_v14.py e de montar_marcas_v14.py:
    python data/audits/didatico_v14_20261019/gerar_config_v14.py
Origem: a avaliação dos gaps da v13 (data/audits/avaliacao_gaps_v13_20261019) e as decisões do pesquisador de 19/10/2026. Muda:
- insumos: formação v14 (liquidez em dois níveis: a regra da v13 e, só quando nenhum papel passa nela, presença de 0,90 ou 6 meses de
  histórico; JSL pela série B3; candidatos corrigidos), metadados de
  linhagem v14, painel de escala v14, base anterior v13 e marcas v14;
- minimum_presence = 0,90 (o piso do nível flexível da formação; as linhas do nível principal têm presença de pelo menos 0,95);
- minimum_prior_usable_quarters = null: a maturação sai da base principal (decisão do pesquisador). A contagem ex ante
  prior_eligible_formations continua na base e serve à avaliação fora da amostra;
- diagnostic_labels = "v14" (o rótulo do histórico incompleto segue a razão da formação);
- cenários novos:
  - com_maturacao_4: a regra de 4 formações elegíveis anteriores da v13;
  - liquidez_v13: sem as linhas escolhidas pelo nível flexível (marca liquidez_flexivel), com presença de 0,95: a regra de liquidez da v13;
  - sem_historico_curto, sem_ativo_anterior_individual e sem_contexto_restrito_superado (marcas da v14);
  - com_maturacao_4_sem_antecessora: a mesma regra sem as formações da antecessora do D1 (era sem_maturacao_antecessora);
  - os cenários sem_maturacao e sem_maturacao_antecessora da v13 saem da lista (sem regra de maturação, seriam iguais à base principal),
    e o automático maturacao_v8 só existe com regra de maturação.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v13.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v14.json"
F = ROOT / "data/audits/formacao_v14_20261019"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
FLAGS = [["sem_historico_curto", "historico_menor_que_um_ano",
          "Sem as linhas cujo papel tem menos de um ano de listagem na formação (entram pela regra de 6 meses da v14)"],
         ["sem_ativo_anterior_individual", "ativo_anterior_individual",
          "Sem as linhas cujo ativo médio usa o saldo individual do ano anterior (passagem ao consolidado; hipótese da v14)"],
         ["sem_contexto_restrito_superado", "contexto_restrito_superado",
          "Sem as linhas cujo lucro, ROA ou FCO usa uma rota antes bloqueada por linha restrita do mesmo período (hipótese da v14)"]]
DICTIONARY = {
    "liquidez_flexivel": ("Papel escolhido pelo nível flexível da liquidez (v14)", "booleano",
                          "Nenhum papel da companhia passava na regra da v13 (presença de 0,95 e um ano); este passa com 0,90 ou 6 meses de listagem."),
    "historico_menor_que_um_ano": ("Papel com menos de um ano de listagem na formação (v14)", "booleano",
                                   "Entra pelo nível flexível (fallback_minimum_history_days = 182); a presença é medida na janela que o papel tem."),
    "ativo_anterior_individual": ("Ativo médio com o saldo individual do ano anterior (v14)", "booleano",
                                  "Passagem do individual ao consolidado: o consolidado do ano anterior não existe ou veio como zero no comparativo."),
    "contexto_restrito_superado": ("Rota antes bloqueada por linha restrita do mesmo período (v14)", "booleano",
                                   "restricted_context_action: os operandos selecionados são válidos e do mesmo documento ou de um posterior."),
}
GRETL = {"liquidez_flexivel": "liq_fallback", "historico_menor_que_um_ano": "short_listing", "ativo_anterior_individual": "prior_assets_indiv", "contexto_restrito_superado": "restricted_ctx"}


def main():
    base = load_config_file(BASE)
    scenarios = [s for s in base["sensitivity_scenarios"] if s[0] not in ("sem_maturacao", "sem_maturacao_antecessora")]
    scenarios += [["com_maturacao_4", {"minimum_prior_usable_quarters": 4}],
                  ["com_maturacao_4_sem_antecessora", {"minimum_prior_usable_quarters": 4, "maturity_predecessors": []}],
                  ["liquidez_v13", {"minimum_presence": 0.95, "exclusion_flags": [
                      {"code": "liquidez_flexivel", "column": "liquidez_flexivel",
                       "explanation": "Papel escolhido pelo nível flexível da liquidez (fora da regra de liquidez da v13)"}]}]]
    entries = list(base["dictionary"])
    if {e["variable"] for e in entries} & set(DICTIONARY):
        raise SystemExit("entrada repetida no dicionário")
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v]) for v, (d, u, l) in DICTIONARY.items()]
    cfg = {
        "extends": "prepare_didactic_panel_v13.json",
        "method_version": "didactic-panel-14",
        "output": "../data/exports/mestrado_didatico_v14_20261019",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "lineage": rel(O / "metadados_v14.parquet"),
            "scale_panel": rel(ROOT / "data/exports/v14_20261019/painel_fundamentos.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v13_20261018/base_principal.parquet",
            "row_flags": rel(O / "marcas_v14.csv"),
        },
        "minimum_presence": 0.90,
        "minimum_prior_usable_quarters": None,
        "diagnostic_labels": "v14",
        "scenario_flags": base["scenario_flags"] + FLAGS,
        "sensitivity_scenarios": scenarios,
        "export_columns": list(dict.fromkeys(base["export_columns"] + list(DICTIONARY))),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT)), "cenarios": [s[0] for s in scenarios]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
