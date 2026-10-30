"""Gera a configuração da base v16.2: examples/prepare_didactic_panel_v16_2.json, a da v16.1 (já achatada) com os insumos da v16.2.
Executar da raiz, depois da trava da formação v16.2 e dos passos de metadados, revisões conhecidas, marcas e regra B3 desta pasta:
python data/audits/didatico_v16_2_20261030/gerar_config_v16_2.py
As regras de seleção, os cenários, as regressoras, os conjuntos, as marcas de companhia (new_v16) e o dicionário (com a errata do beta da
v16.1) são os da v16.1. Mudam:
- inputs.panel, returns e fallback_panel: a formação v16.2 (painel contábil v16.2);
- inputs.lineage, row_flags e scope_equivalence: os desta pasta;
- inputs.scale_panel: o painel contábil v16.2; inputs.previous_sample: a base v16.1;
- method_version e output.
Alertas de comparabilidade, correções de valor, universo, referência e inventário de documentos ficam os da v16: a v16.2 não muda as
chaves da formação, e nenhuma companhia das correções de valor muda na v16.2 (conferido aqui em todas as correções, não só nas novas).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
BASE = EXAMPLES / "prepare_didactic_panel_v16_1.json"
TARGET = EXAMPLES / "prepare_didactic_panel_v16_2.json"
FORMATION = ROOT / "data/audits/formacao_v16_2_20261030"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()


def main():
    trava = json.loads((FORMATION / "trava_formacao_v16_2.json").read_text("utf8"))
    if not trava.get("tudo_ok"):
        raise SystemExit("a trava da formação v16.2 não passou")
    cfg = json.loads(BASE.read_text("utf8"))
    if cfg["output"] != "../data/exports/mestrado_didatico_v16_1_20261029" or cfg["method_version"] != "didactic-panel-16.1":
        raise SystemExit("configuração da v16.1 inesperada")
    kept = {k: cfg["inputs"][k] for k in ("comparability_alerts", "value_corrections")}
    corrections = pl.read_csv((EXAMPLES / kept["value_corrections"]).resolve(), infer_schema_length=0)
    changed = set(json.loads((ROOT / "data/audits/v16_2_20261030/painel/release_panel_v16_2.json").read_text("utf8"))["allowed_changes"])
    if set(corrections["company_id"]) & changed:
        raise SystemExit(f"companhia das correções de valor muda na v16.2: {sorted(set(corrections['company_id']) & changed)}")
    cfg["inputs"].update({
        "panel": rel(FORMATION / "resultado/painel_formacao.parquet"),
        "returns": rel(FORMATION / "resultado/retornos_formacao.parquet"),
        "fallback_panel": rel(FORMATION / "resultado/demonstracoes_anteriores.parquet"),
        "lineage": rel(O / "metadados_v16_2.parquet"),
        "row_flags": rel(O / "marcas_v16_2.csv"),
        "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"),
        "scale_panel": rel(ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"),
        "previous_sample": "../data/exports/mestrado_didatico_v16_1_20261029/base_principal.parquet",
    })
    missing = [k for k, p in cfg["inputs"].items() if isinstance(p, str) and not (EXAMPLES / p).resolve().exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    cfg["method_version"] = "didactic-panel-16.2"
    cfg["output"] = "../data/exports/mestrado_didatico_v16_2_20261030"
    cfg["flattened_from"] = {"configuration": BASE.name, "extends_chain": cfg.get("flattened_from", {}).get("extends_chain", []),
                             "previous_flattened_from": cfg.get("flattened_from", {}).get("configuration")}
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"principal": TARGET.relative_to(ROOT).as_posix(), "insumos_trocados": 8, "mantidos_da_v16": kept}, ensure_ascii=False))


if __name__ == "__main__":
    main()
