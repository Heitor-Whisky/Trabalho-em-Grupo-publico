"""Gera a configuração da base v12.3: examples/prepare_didactic_panel_v12_3.json, herdando da v12.2 ("extends").

Executar da raiz, depois de montar_marcas_v12_3.py e de setor_predominancia/periodos.py:
    python data/audits/didatico_v12_3_20261018/gerar_config_v12_3.py
Muda em relação à v12.2 (plano v12.3 da auditoria geral de 18/10/2026):
- insumos: formação v12.3 (capitalização corrigida da v12.3; sinais iguais aos da v12.2) e marcas v12.3;
- B/M nulo com patrimônio <= 0 (positive_numerator na regressora bm, decisão do pesquisador): em features e nas cópias de features dos
  cenários crescimento_ttm_no_corte e ampliado_obrigatorio; o cenário bm_com_pl_negativo refaz a base com a regressora da v12.2;
- sector_periods: setor por predominância de segmento (> 50% da receita) dos emissores sem setor principal (setor_predominancia/);
- cenários: sem_direitos_economicos, sem_capitalizacao_corrigida, sem_capitalizacao_restrita e sem_evento_societario_sem_alerta (marcas de
  montar_marcas_v12_3.py; as duas últimas respondem aos achados R1 e E2 da auditoria independente da v12.3);
- dicionário e Gretl das marcas novas; a definição do B/M diz a regra nova.
"""
import copy
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v12_2.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v12_3.json"
F = ROOT / "data/audits/formacao_v12_3_20261018"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
SCENARIOS = [["sem_direitos_economicos", "capitalizacao_direitos_economicos",
              "Sem as linhas em que o valor das ON de Gol, Azul e Track & Field segue a razão de direitos econômicos (escolha metodológica da v12.3)"],
             ["sem_capitalizacao_corrigida", "capitalizacao_corrigida",
              "Sem as linhas cuja quantidade de ações do FF3 foi corrigida por potência de 10 ou cuja PN foi avaliada pela unit (erros com evidência, v12.3)"],
             ["sem_capitalizacao_restrita", "capitalizacao_restrita",
              "Sem as linhas cujo valor de mercado foi restrito (nulo) na v12.3; elas já ficam fora do conjunto mercado"],
             ["sem_evento_societario_sem_alerta", "evento_societario_sem_alerta",
              "Sem as linhas cujo retorno ou fundamento atravessa um evento societário sem alerta de comparabilidade (Odontoprev e Bradesco Saúde, 2026)"]]
DICTIONARY = {
    "capitalizacao_direitos_economicos": ("O valor das ON da linha segue a razão de direitos econômicos da PN (Gol 1/35, Azul 1/75, Track & Field 1/10; v12.3)", "booleano",
                                          "Escolha metodológica de 18/10/2026; a convenção do FF3 (ON ao preço da PN) fica como variante da estimação e cenário sem_direitos_economicos."),
    "capitalizacao_corrigida": ("A capitalização do FF3 no mês da formação foi corrigida: quantidade por potência de 10 ou PN pela unit (v12.3)", "booleano",
                                "Erro com evidência (fator exato e documento vizinho; composição da unit IGTI11); data/research/ff3_capitalizacao_v12_3_20261018; cenário sem_capitalizacao_corrigida."),
    "capitalizacao_restrita": ("O valor de mercado do FF3 no mês da formação foi restrito (nulo) na v12.3", "booleano",
                               "Salto que reverte com quantidade sem evento ou preço repetido de classe ilíquida, ou caso examinado; ln_me e B/M nulos; cenário sem_capitalizacao_restrita."),
    "evento_societario_sem_alerta": ("O retorno ou o fundamento da linha atravessa um evento societário sem alerta de comparabilidade (v12.3)", "booleano",
                                     "Odontoprev: incorporação com a Bradesco Saúde em maio de 2026 (ODPV3 → SAUD3); cenário sem_evento_societario_sem_alerta."),
}
GRETL = {"capitalizacao_direitos_economicos": "cap_econ_rights", "capitalizacao_corrigida": "cap_fixed", "capitalizacao_restrita": "cap_restricted",
         "evento_societario_sem_alerta": "event_no_alert"}
BM_LIMITATION = ("Patrimônio da linhagem contábil (conhecido na formação) e valor de mercado do FF3 (capitalização corrigida da v12.3); nulo com patrimônio "
                 "menor ou igual a zero (convenção de Fama-French, v12.3); o cenário bm_com_pl_negativo mantém o patrimônio negativo, como na v12.2.")


def with_positive_bm(features):
    out = copy.deepcopy(features)
    hits = [f for f in out if f.get("name") == "bm"]
    if len(hits) != 1 or hits[0]["transform"] != "ratio":
        raise SystemExit("regressora bm não encontrada")
    hits[0]["positive_numerator"] = True
    hits[0]["limitation"] = BM_LIMITATION
    return out


def main():
    base = load_config_file(BASE)
    entries = list(base["dictionary"])
    clash = {e["variable"] for e in entries} & set(DICTIONARY)
    if clash:
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(clash)))
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, gretl_name=GRETL[v]) for v, (d, u, l) in DICTIONARY.items()]
    scenarios = []
    for name, over in base["sensitivity_scenarios"]:
        over = dict(over) if isinstance(over, dict) else over
        if isinstance(over, dict) and "features" in over:
            over["features"] = with_positive_bm(over["features"])
        scenarios.append([name, over])
    scenarios.append(["bm_com_pl_negativo", {"features": copy.deepcopy(base["features"])}])
    periods = json.loads((O / "setor_predominancia/periodos_setor.json").read_text("utf8"))["sector_periods"]
    cfg = {
        "extends": "prepare_didactic_panel_v12_2.json",
        "method_version": "didactic-panel-12.3",
        "output": "../data/exports/mestrado_didatico_v12_3_20261018",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet",
            "row_flags": rel(O / "marcas_v12_3.csv"),
        },
        "features": with_positive_bm(base["features"]),
        "sensitivity_scenarios": scenarios,
        "sector_periods": periods,
        "scenario_flags": base["scenario_flags"] + SCENARIOS,
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT)), "cenarios": len(scenarios), "periodos_setor": len(periods)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
