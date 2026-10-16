"""Gera examples/prepare_didactic_panel_v9.json a partir da configuração v8, com as mudanças explícitas da v9.

Executar da raiz: python data/audits/didatico_v9_20261003/gerar_config_v9.py
Mudanças (todas listadas aqui; o resto é idêntico à v8). Plano: docs/pesquisa/PLANO_BASE_V9_ADIADO.md.
- insumos: formação v9 (painel v10g com as 58 recuperadas, correções de retorno confirmadas), linhagem v10g, universo v9
  da round14 (as 337, com a decisão de cada uma), alertas por janela e documentos v10g (períodos do crescimento);
- ponto 2: winsorização dos indicadores sobre a população elegível na formação (os retornos seguem na amostra realizada);
- ponto 3: maturação pelas datas anteriores elegíveis na formação (decisão do pesquisador; cenário maturacao_v8 com a regra
  antiga) e colunas do tempo do retorno;
- ponto 4: alertas por janela; neutros (não marcam janela_com_alerta) os estados sem dúvida de fonte;
- ponto 5: período comparado e alertas do crescimento da receita (base pequena: 1% do ativo, anualizado);
- ponto 6: cobertura por companhia (limiares 4, 8 e 12);
- ponto 7: PRIO Forte restrita a 31/03/2015–06/01/2023 (data de formação e janela de retorno) e marca das recuperadas.
"""
import copy
import json
from pathlib import Path

ROOT = Path.cwd()
V8 = ROOT / "examples/prepare_didactic_panel_v8.json"
OUT = ROOT / "examples/prepare_didactic_panel_v9.json"
NEUTRAL = ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo"]


def main():
    cfg = json.loads(V8.read_text("utf8"))
    v9 = copy.deepcopy(cfg)
    v9["method_version"] = "didactic-panel-9-v10g-recuperadas-revisao"
    v9["output"] = "../data/exports/mestrado_didatico_v9_20261003"
    v9["inputs"] |= {"panel": "../data/audits/formacao_v9_20261003/resultado/painel_formacao.parquet",
                     "returns": "../data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet",
                     "lineage": "../data/audits/didatico_v9_20261003/metadados_v10g.parquet",
                     "universe": "../data/research/round14/universo_v9.parquet",
                     "previous_sample": "../data/exports/mestrado_didatico_v8_20261002/base_principal.parquet",
                     "window_alerts": "../data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet",
                     "documents": "../data/audits/v10g_20261003/documents_v10g.parquet"}
    v9["winsorization"] = {**cfg["winsorization"], "population": "formation_eligible"}
    v9["maturity_basis"] = "formation_eligible"
    v9["return_timing_columns"] = True
    v9["window_alerts"] = {"neutral_values": NEUTRAL}
    v9["revenue_growth_period"] = {"small_base_annual_pct": 1.0}
    v9["company_coverage"] = {"short_series_thresholds": [4, 8, 12]}
    v9["company_periods"] = [{"company_id": "BR_CVM_027740", "start": "2015-03-31", "end": "2023-01-06",
                              "reason": "PRIO Forte (ex-Dommo/OGX Petróleo): só o período listado como OGSA3/DMMO3 (round14)"}]
    v9["recovered_company"] = True
    dictionary = {d["variable"]: d for d in v9["dictionary"]}
    alerts = [
        ("return_cross_check", "Conferência do retorno da janela entre o Yahoo e a série de retorno total da B3", "categoria",
         "concordante (até 1 pp), divergencia_1_5pp, corrigido_para_b3, yahoo_confirmado, divergente_inconclusivo, corrigir_nao_aplicado, "
         "sem_comparacao_b3_quebra, somente_b3, somente_yahoo (data/audits/revisao_v9_20261003)."),
        ("restituicao_capital_na_janela", "Restituição de capital em dinheiro com data ex na janela de retorno", "booleano",
         "Evento REST CAP DIN da B3; o Yahoo deixou de ajustar vários desses casos."),
        ("provento_repetido_na_janela", "Provento em dinheiro repetido na fonte da B3 numa janela com retorno da B3", "categoria",
         "parcelas, repeticao, inconclusivo ou codigo_duplo, pelo teste do movimento bruto no dia ex."),
        ("ret_alt_prov_rep_pct", "Retorno alternativo da B3 contando as parcelas repetidas", "pontos percentuais", "Só nas janelas com provento repetido."),
        ("marca_x_sem_fator_na_janela", "Marca ex 'X' da COTAHIST sem fator registrado na janela", "booleano", "Bonificação ou grupamento que a B3 pode não registrar."),
        ("situacao_especial_na_janela", "Pregões em situação especial (BDI 05, 06, 07, 08 ou 58) na janela de retorno", "booleano",
         "Recuperação judicial ou extrajudicial, sancionada, concordatária ou 'Outros'; nas 277 só 05 a 08 (a extração delas exclui o 58)."),
        ("dias_situacao_especial", "Número de pregões em situação especial na janela de retorno", "pregões", ""),
        ("bdi58_na_janela", "Pregões BDI 58 ('Outros') na janela de retorno", "booleano", "Só nas recuperadas, cuja política de preços v2 aceita o BDI 58 com alerta."),
    ]
    for variable, definition, unit, limitation in alerts:
        dictionary[variable] = {"variable": variable, "definition": definition, "unit": unit, "formula": "", "limitation": limitation}
    v9["dictionary"] = list(dictionary.values())
    OUT.write_text(json.dumps(v9, ensure_ascii=False, indent=2), encoding="utf8")
    changed = sorted(k for k in v9 if v9[k] != cfg.get(k))
    print("ok", OUT.relative_to(ROOT), "chaves alteradas:", changed)


if __name__ == "__main__":
    main()
