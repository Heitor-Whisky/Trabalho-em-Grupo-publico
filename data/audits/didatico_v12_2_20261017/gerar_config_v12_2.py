"""Gera a configuração da base v12.2: examples/prepare_didactic_panel_v12_2.json, herdando da v12.1 ("extends").

Executar da raiz, depois de montar_marcas_v12_2.py: python data/audits/didatico_v12_2_20261017/gerar_config_v12_2.py
Muda em relação à v12.1 (revisão da auditoria independente da v12.1, 17/10/2026):
- insumos: formação v12.2 (os sinais de mercado com as correções de eventos e a capitalização da Copel corrigida), marcas v12.2; as janelas
  de retorno, os alertas de janela e de comparabilidade e as janelas testadas para provento são os da v12.1 (iguais na formação v12.2);
- prior_eligible_count: exporta prior_eligible_formations, a contagem de formações elegíveis anteriores conhecida na formação (a da
  maturação), para limiares de histórico sem informação posterior;
- cenários: sem_sinal_mercado_ajustado e sem_capitalizacao_pos_documento (marcas de montar_marcas_v12_2.py);
- exportação: mom_adjustment, beta_months_replaced e beta_months_excluded da formação; dicionário e Gretl das colunas novas.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v12_1.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v12_2.json"
F = ROOT / "data/audits/formacao_v12_2_20261017"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
SCENARIOS = [["sem_sinal_mercado_ajustado", "sinal_mercado_ajustado",
              "Sem as linhas cujo momento ou beta mudou pela propagação das correções de eventos (mês da B3, mês excluído do beta ou momento ajustado)"],
             ["sem_capitalizacao_pos_documento", "capitalizacao_pos_documento",
              "Sem as linhas cujo valor de mercado do FF3 inclui um evento de capital posterior ao documento da CVM (diferenças explicadas)"]]
EXPORT = ["mom_adjustment", "beta_months_replaced", "beta_months_excluded"]
DICTIONARY = {
    "sinal_mercado_ajustado": ("O momento ou o beta da linha mudou pela propagação das correções de eventos (v12.2)", "booleano",
                               "Mês reconstruído pela série B3, mês excluído do beta ou momento ajustado ou restrito; cenário sem_sinal_mercado_ajustado."),
    "capitalizacao_pos_documento": ("O valor de mercado do FF3 inclui um evento de capital posterior ao documento da CVM da classe (v12.2)", "booleano",
                                    "Diferença explicada (conversão de classe, classe nova ou bonificação); cenário sem_capitalizacao_pos_documento."),
    "prior_eligible_formations": ("Formações anteriores elegíveis da companhia conhecidas na formação (a contagem da maturação)", "contagem",
                                  "Conhecida na formação; com a antecessora do D1 quando há maturity_predecessors. Serve a limiares de histórico ex ante."),
    "mom_adjustment": ("Ajuste do momento pela propagação das correções de eventos", "categoria",
                       "b3_mensal (meses da série B3), janela_corrigida (fator k da janela corrigida), restrito (momento nulo) ou vazio."),
    "beta_months_replaced": ("Meses da janela do beta com o retorno da série B3 no lugar do Yahoo", "contagem",
                             "Divergência acima de 5 pp entre Yahoo e B3 nas mesmas datas, ou mês de janela corrigida."),
    "beta_months_excluded": ("Meses da janela do beta excluídos por estarem em janela corrigida ou suspensa sem reconstrução", "contagem",
                             "Janelas com |ln k| > 1% ou k desconhecido; o beta exige 24 meses depois da exclusão."),
}
GRETL = {"sinal_mercado_ajustado": "signal_adjusted", "capitalizacao_pos_documento": "cap_after_doc", "prior_eligible_formations": "prior_eligible",
         "beta_months_replaced": "beta_months_b3", "beta_months_excluded": "beta_months_excl"}


def main():
    base = load_config_file(BASE)
    entries = list(base["dictionary"])
    clash = {e["variable"] for e in entries} & set(DICTIONARY)
    if clash:
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(clash)))
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, **({"gretl_name": GRETL[v]} if v in GRETL else {}))
                for v, (d, u, l) in DICTIONARY.items()]
    cfg = {
        "extends": "prepare_didactic_panel_v12_1.json",
        "method_version": "didactic-panel-12.2",
        "output": "../data/exports/mestrado_didatico_v12_2_20261017",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v12_1_20261017/base_principal.parquet",
            "row_flags": rel(O / "marcas_v12_2.csv"),
        },
        "prior_eligible_count": True,
        "scenario_flags": base["scenario_flags"] + SCENARIOS,
        "export_columns": list(dict.fromkeys(base["export_columns"] + EXPORT)),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
