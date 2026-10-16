"""Gera as configurações da base didática v11 a partir da v9, com as mudanças explícitas da v11.

Executar da raiz: python data/audits/didatico_v11_20261004/gerar_config_v11.py <marco>
  v11a -> data/audits/didatico_v11_20261004/config_v11a.json (marco interno: correções sobre o painel v10g)
  v11  -> examples/prepare_didactic_panel_v11.json (entrega: painel contábil v11)
Mudanças (todas listadas aqui; o resto é idêntico à v9). Plano: docs/pesquisa/PLANO_V11.md.
- insumos: formação v11 do marco (painel v10g no v11a; painel v11 na entrega), linhagem e documentos do painel do marco,
  universo v11 da round15 (as 337 da round14 mais as 32), alertas de janela v11, alertas de comparabilidade e correções de
  valor da revisão v11, demonstrações anteriores da formação (regras R1/R2);
- correção temporal: feature_knowledge = available_by_signal (D3);
- winsorização: limites só com valores admissíveis e NA na cópia winsorizada dos não admissíveis (D8);
- retornos: colunas de correção e de suspensão exportadas também na base principal e no Gretl;
- cenários: mínimo de 20 e de 16 observações (D1, contagem própria na principal e na comum), demonstração anterior R1 e
  R2 (D5, só sensibilidade), sem demonstração repetida (restrição do Gretl), sem as companhias novas da v11 (sem_novas_v11),
  sem quebra de comparabilidade (D10), sem a janela da GOL de 30/06/2025 (D7);
- macrossetores: os dois setores novos das 32 (holdings) seguem o macrossetor do setor operacional correspondente;
- company_periods: PRIO Forte como na v9 e o regime Atom do Fictor (tema E12), cada um com o setor CVM do FCA vigente no período
  (regra geral E12-07; na PRIO Forte é o mesmo do cadastro).
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V9 = ROOT / "examples/prepare_didactic_panel_v9.json"
REV = "../data/audits/revisao_v11_20261004"
MARCOS = {
    "v11a": dict(target=O / "config_v11a.json", base="../../..", output="data/audits/didatico_v11_20261004/marco_v11a",
                 formation="data/audits/formacao_v11_20261004/resultado_v11a", lineage="data/audits/didatico_v9_20261003/metadados_v10g.parquet",
                 documents="data/audits/v10g_20261003/documents_v10g.parquet", alerts="data/audits/revisao_v11_20261004/alertas/alertas_janela_v11a.parquet",
                 comparability="data/audits/revisao_v11_20261004/alertas/alertas_comparabilidade_v11a.csv"),
    "v11": dict(target=ROOT / "examples/prepare_didactic_panel_v11.json", base="..", output="data/exports/mestrado_didatico_v11_20261004",
                formation="data/audits/formacao_v11_20261004/resultado", lineage="data/audits/didatico_v11_20261004/metadados_v11.parquet",
                documents="data/audits/v11_20261004/documents_v11.parquet", alerts="data/audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet",
                comparability="data/audits/revisao_v11_20261004/alertas/alertas_comparabilidade_v11.csv"),
}
HOLDING_SECTORS = {"Emp. Adm. Part. - Embalagens": "Embalagens", "Emp. Adm. Part. - Serviços médicos": "Serviços médicos"}
RETURN_AUDIT = {"return_original_3m": "ret3m_orig", "return_correction_3m": "ret3m_corr", "return_correction_type_3m": "ret3m_corr_type",
                "entry_price_source_3m": "ret3m_source"}


PERIOD_SECTORS = {
    "BR_CVM_027740": ("Petróleo e Gás", "PRIO Forte: setor do cadastro igual ao do FCA no período (verificação do E12)"),
    "BR_CVM_015423": ("Emp. Adm. Part. - Sem Setor Principal", "Atom/Fictor: FCA de 2017 v6 (14/07/2017) a 2024 v2 (20/12/2024), 'Emp. Adm. Part. - Sem Setor "
                      "Principal' (E12, fontes/ e verificacao.json); o cadastro atual diz 'Emp. Adm. Part. - Alimentos' (regime Fictor)")}
NEW_NEUTRAL = ["corrigido_documental", "saida_opa_dinheiro"]  # windows corrected by documentary evidence or valued at the cash tender price


def comparability(path):
    """The verified comparability alerts; the provisional file (E13 not yet verified) only for a test of the v11a milestone."""
    if (ROOT / path).exists():
        return path
    provisional = path.replace(".csv", "_provisorio.csv")
    if sys.argv[1] == "v11a" and (ROOT / provisional).exists():
        print("AVISO: alertas de comparabilidade provisórios (E13 sem verificação)")
        return provisional
    raise SystemExit(f"alertas de comparabilidade ausentes: {path}")


def main():
    marco = MARCOS[sys.argv[1]]
    cfg = json.loads(V9.read_text("utf8"))
    v11 = copy.deepcopy(cfg)
    rel = lambda p: f"{marco['base']}/{p}"
    v11["method_version"] = "didactic-panel-11-revisao-completa" + ("-marco-a" if sys.argv[1] == "v11a" else "")
    v11["output"] = rel(marco["output"])
    v11["inputs"] = {k: rel(v[3:]) if isinstance(v, str) and v.startswith("../") else v for k, v in cfg["inputs"].items()}
    v11["inputs"] |= {"panel": rel(marco["formation"] + "/painel_formacao.parquet"), "returns": rel(marco["formation"] + "/retornos_formacao.parquet"),
                      "lineage": rel(marco["lineage"]), "documents": rel(marco["documents"]), "universe": rel("data/research/round15/universo_v11.parquet"),
                      "previous_sample": rel("data/exports/mestrado_didatico_v9_20261003/base_principal.parquet"),
                      "window_alerts": rel(marco["alerts"]),
                      "comparability_alerts": rel(comparability(marco["comparability"])),
                      "value_corrections": rel("data/audits/revisao_v11_20261004/correcoes/correcoes_valor.csv"),
                      "fallback_panel": rel(marco["formation"] + "/demonstracoes_anteriores.parquet")}
    v11["window_alerts"] = {**cfg["window_alerts"], "neutral_values": list(dict.fromkeys(cfg["window_alerts"]["neutral_values"] + NEW_NEUTRAL))}
    v11["feature_knowledge"] = "available_by_signal"
    v11["winsorization"] = {**cfg["winsorization"], "admissible_only": True, "na_inadmissible": True}
    v11["minimum_observation_scenarios"] = {"thresholds": [20, 16], "common_set": "ampliado"}
    v11["statement_fallback"] = {"scenarios": ["R1", "R2"]}
    v11["statement_reuse_scenario"] = True
    v11["company_flags"] = [{"name": "new_v11", "column": "new_v11", "gretl": "new_v11", "scenario": "sem_novas_v11",
                             "explanation": "Companhia nova na v11 (round15: 12 por correção da contagem de DFP, 20 pela safra 2025)"}]
    v11["scenario_flags"] = [["sem_gol_20250630", "janela_reorganizacao_gol", "Janela da GOL de 30/06/2025 (reorganização, saltos sem evento)"],
                             ["sem_subscricoes_incertas", "subscricao_banda_maior_1pp",
                              "Sem as janelas de subscrição reconstruídas (E10) em que um tique do direito pesa mais de 1 pp"]]
    v11["export_columns"] = list(dict.fromkeys(cfg["export_columns"] + list(RETURN_AUDIT) + ["return_correction_evidence_3m"]))
    v11["gretl_export"] = {**cfg["gretl_export"], "columns": {**cfg["gretl_export"]["columns"], **RETURN_AUDIT}}
    mapping = dict(cfg["sector_groups"]["mapping"])
    for holding, operating in HOLDING_SECTORS.items():
        if holding not in mapping:
            if operating not in mapping:
                raise ValueError(f"setor operacional sem macrossetor: {operating}")
            mapping[holding] = mapping[operating]
    v11["sector_groups"] = {**cfg["sector_groups"], "mapping": mapping}
    fictor = O.parent / "revisao_v11_20261004/evidencias/E12_fictor_atom/company_periods.json"
    if fictor.exists():
        v11["company_periods"] = cfg["company_periods"] + json.loads(fictor.read_text("utf8"))
    # General rule of the v11 (E12-07, verified): every company_periods entry uses the CVM sector of the FCA in force in the period.
    for period in v11["company_periods"]:
        sector, evidence = PERIOD_SECTORS[period["company_id"]]
        period.update(sector=sector, sector_evidence=evidence)
    dictionary = {d["variable"]: d for d in v11["dictionary"]}
    for variable, definition, unit, limitation in [
        ("return_original_3m", "Retorno da janela pelo provedor antes da correção ou da suspensão", "fração", "Só nas janelas corrigidas ou suspensas."),
        ("return_correction_3m", "Correção aplicada ao retorno (corrigido menos original)", "fração", "Nula nas suspensões."),
        ("return_correction_type_3m", "Tipo da correção do retorno", "categoria",
         "b3_series (série de retorno total da B3), documental (reconstrução com fonte primária), opa_cash_exit (preço de OPA em dinheiro) ou suspend."),
        ("return_correction_evidence_3m", "Evidência da correção ou da suspensão do retorno", "texto", "Fonte primária e regra aplicada."),
        ("entry_price_source_3m", "Fonte dos preços da janela de retorno", "categoria", "Yahoo, série B3, reconstrução documental ou OPA."),
        ("janela_reorganizacao_gol", "Janela da GOL de 30/06/2025, durante a reorganização (saltos sem evento)", "booleano",
         "Incluída com alerta (D7); cenário sem_gol_20250630."),
        ("subscricao_banda_maior_1pp", "Janela de subscrição reconstruída pelo preço observado do direito com um tique acima de 1 pp do retorno", "booleano",
         "Tema E10; cenário sem_subscricoes_incertas.")]:
        dictionary[variable] = {"variable": variable, "definition": definition, "unit": unit, "formula": "", "limitation": limitation}
    v11["dictionary"] = list(dictionary.values())
    marco["target"].parent.mkdir(parents=True, exist_ok=True)
    marco["target"].write_text(json.dumps(v11, ensure_ascii=False, indent=2), encoding="utf8")
    changed = sorted(k for k in v11 if v11[k] != cfg.get(k))
    print("ok", marco["target"].relative_to(ROOT), "chaves alteradas:", changed)


if __name__ == "__main__":
    main()
