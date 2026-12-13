"""Gera a configuração da base v16: examples/prepare_didactic_panel_v16.json, a da v15.5 (achatada, sem extends) com os insumos da v16.

Executar da raiz, depois da trava da formação v16 e dos passos de metadados, revisões conhecidas, marcas, regra B3, alertas e correções
desta pasta: python data/audits/didatico_v16_20261028/gerar_config_v16.py
As regras de seleção, os cenários, as regressoras e os conjuntos são os da v15.5. Mudam:
- inputs.panel, returns e fallback_panel: a formação v16 (painel contábil v16, RUMO3 da Rumo Logística, correção 5 nos betas);
- inputs.lineage, row_flags, scope_equivalence, comparability_alerts e value_corrections: os desta pasta;
- inputs.universe e registry: os da v16 (data/research/round19, com a Rumo Logística); inputs.documents: o inventário v16;
  inputs.scale_panel: o painel contábil v16; inputs.previous_sample: a base v15.5;
- company_flags e gretl_export.columns: new_v16 (cenário sem_novas_v16);
- dictionary_overrides.beta_capm: a seleção prévia da antecessora de outra companhia (correção 5).
maturity_predecessors continua com os 3 pares da v15.5: a Rumo S.A. já é madura pelo histórico da ALLL3, e a regra de maturação só vale
nos cenários com_maturacao_4; o par Rumo S.A. <- Rumo Logística entra só nos betas da formação (signal_previous_selection_predecessors).
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
BASE = EXAMPLES / "prepare_didactic_panel_v15_5.json"
TARGET = EXAMPLES / "prepare_didactic_panel_v16.json"
FORMATION = ROOT / "data/audits/formacao_v16_20261028"
R19 = ROOT / "data/research/round19"
V16 = ROOT / "data/audits/v16_20261028"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
EXPECTED_V15_5 = {"panel": "../data/audits/formacao_v15_5_20261028/resultado/painel_formacao.parquet",
                  "lineage": "../data/audits/didatico_v15_1_20261026/metadados_v15_1.parquet",
                  "universe": "../data/research/round17/universo_v12.parquet", "registry": "../data/research/round17/companies_reference_v12.parquet",
                  "row_flags": "../data/audits/didatico_v15_3_20261027/marcas_v15_3.csv",
                  "scope_equivalence": "../data/audits/didatico_v15_1_20261026/equivalencia_escopo_b3.csv"}
NEW_FLAG = {"name": "new_v16", "column": "new_v16", "gretl": "new_v16", "scenario": "sem_novas_v16",
            "explanation": "Companhia nova na v16 (Rumo Logística, CVM 023450, antecessora da Rumo S.A.)"}
BETA = ("Até 60 meses antes da formação, mínimo de 24. Em sucessões documentadas, os meses do antecessor até a data da sucessão; desde a "
        "v15.5 o mês do sucessor que atravessa essa data sai da série, para que nenhum mês conte duas vezes (ELPL3 e PCAR3, 28 linhas da "
        "formação). Desde a v16, numa companhia sucessora de outra (Ambev, Méliuz, AES Tietê e Rumo S.A.), a série usa também os meses dos "
        "papéis que a antecessora selecionou antes (signal_previous_selection_predecessors).")


def main():
    trava = json.loads((FORMATION / "trava_formacao_v16.json").read_text("utf8"))
    if not trava.get("tudo_ok"):
        raise SystemExit("a trava da formação v16 não passou")
    cfg = json.loads(BASE.read_text("utf8"))
    for k, v in EXPECTED_V15_5.items():
        if cfg["inputs"][k] != v:
            raise SystemExit(f"insumo {k} da base v15.5 inesperado: {cfg['inputs'][k]}")
    cfg["inputs"].update({
        "panel": rel(FORMATION / "resultado/painel_formacao.parquet"),
        "returns": rel(FORMATION / "resultado/retornos_formacao.parquet"),
        "fallback_panel": rel(FORMATION / "resultado/demonstracoes_anteriores.parquet"),
        "lineage": rel(O / "metadados_v16.parquet"),
        "universe": rel(R19 / "universo_v16.parquet"),
        "registry": rel(R19 / "companies_reference_v16.parquet"),
        "previous_sample": "../data/exports/mestrado_didatico_v15_5_20261028/base_principal.parquet",
        "documents": rel(V16 / "documents_v16.parquet"),
        "comparability_alerts": rel(O / "alertas_comparabilidade_v16.csv"),
        "value_corrections": rel(O / "correcoes_valor_v16.csv"),
        "row_flags": rel(O / "marcas_v16.csv"),
        "scale_panel": rel(ROOT / "data/exports/v16_20261028/painel_fundamentos.parquet"),
        "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"),
    })
    missing = [k for k, p in cfg["inputs"].items() if isinstance(p, str) and not (EXAMPLES / p).resolve().exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    if any(f["name"] == "new_v16" for f in cfg["company_flags"]) or "new_v16" in cfg["gretl_export"]["columns"]:
        raise SystemExit("a configuração v15.5 já tem new_v16")
    cfg["company_flags"].append(NEW_FLAG)
    cfg["gretl_export"]["columns"]["new_v16"] = "new_v16"
    cfg["method_version"] = "didactic-panel-16"
    cfg["output"] = "../data/exports/mestrado_didatico_v16_20261028"
    cfg["dictionary_overrides"]["beta_capm"] = {"limitation": BETA}
    cfg["flattened_from"] = {"configuration": BASE.name, "extends_chain": cfg.get("flattened_from", {}).get("extends_chain", [])}
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"principal": TARGET.relative_to(ROOT).as_posix(), "insumos": sorted(cfg["inputs"]), "company_flags": len(cfg["company_flags"])},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
