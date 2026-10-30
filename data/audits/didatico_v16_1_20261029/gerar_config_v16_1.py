"""Gera a configuração da base v16.1: examples/prepare_didactic_panel_v16_1.json, a da v16 (achatada) com os insumos da v16.1.
Executar da raiz, depois da trava da formação v16.1 e dos passos de metadados, revisões conhecidas, marcas e regra B3 desta pasta:
python data/audits/didatico_v16_1_20261029/gerar_config_v16_1.py
As regras de seleção, os cenários, as regressoras, os conjuntos e as marcas de companhia (new_v16) são os da v16. Mudam:
- inputs.panel, returns e fallback_panel: a formação v16.1 (painel contábil v16.1);
- inputs.lineage, row_flags e scope_equivalence: os desta pasta;
- inputs.scale_panel: o painel contábil v16.1; inputs.previous_sample: a base v16;
- dictionary_overrides.beta_capm: o texto da v16 citava a Méliuz entre as sucessoras da correção 5; a sucessora é a IMC (MEAL3, errata);
- method_version e output.
Alertas de comparabilidade, correções de valor, universo, referência e inventário de documentos ficam os da v16: a v16.1 não muda as
chaves da formação nem as companhias das correções de valor (conferido aqui).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
BASE = EXAMPLES / "prepare_didactic_panel_v16.json"
TARGET = EXAMPLES / "prepare_didactic_panel_v16_1.json"
FORMATION = ROOT / "data/audits/formacao_v16_1_20261029"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
BETA_V16_WRONG = "(Ambev, Méliuz, AES Tietê e Rumo S.A.)"
BETA_FIXED = "(Ambev, IMC, AES Tietê e Rumo S.A.)"


def main():
    trava = json.loads((FORMATION / "trava_formacao_v16_1.json").read_text("utf8"))
    if not trava.get("tudo_ok"):
        raise SystemExit("a trava da formação v16.1 não passou")
    cfg = json.loads(BASE.read_text("utf8"))
    kept = {k: cfg["inputs"][k] for k in ("comparability_alerts", "value_corrections")}
    corrections = pl.read_csv((EXAMPLES / kept["value_corrections"]).resolve(), infer_schema_length=0)
    changed = set(json.loads((ROOT / "data/audits/v16_1_20261029/painel/release_panel_v16_1.json").read_text("utf8"))["allowed_changes"])
    if set(corrections.filter(pl.col("variable").is_not_null())["company_id"].tail(3)) & changed:
        raise SystemExit("uma companhia das correções de valor da v16 muda na v16.1: refaça correcoes_valor")
    cfg["inputs"].update({
        "panel": rel(FORMATION / "resultado/painel_formacao.parquet"),
        "returns": rel(FORMATION / "resultado/retornos_formacao.parquet"),
        "fallback_panel": rel(FORMATION / "resultado/demonstracoes_anteriores.parquet"),
        "lineage": rel(O / "metadados_v16_1.parquet"),
        "row_flags": rel(O / "marcas_v16_1.csv"),
        "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"),
        "scale_panel": rel(ROOT / "data/exports/v16_1_20261029/painel_fundamentos.parquet"),
        "previous_sample": "../data/exports/mestrado_didatico_v16_20261028/base_principal.parquet",
    })
    missing = [k for k, p in cfg["inputs"].items() if isinstance(p, str) and not (EXAMPLES / p).resolve().exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    beta = cfg["dictionary_overrides"]["beta_capm"]["limitation"]
    if BETA_V16_WRONG not in beta:
        raise SystemExit("texto do beta da v16 inesperado")
    cfg["dictionary_overrides"]["beta_capm"] = {"limitation": beta.replace(BETA_V16_WRONG, BETA_FIXED)}
    cfg["method_version"] = "didactic-panel-16.1"
    cfg["output"] = "../data/exports/mestrado_didatico_v16_1_20261029"
    cfg["flattened_from"] = {"configuration": BASE.name, "extends_chain": cfg.get("flattened_from", {}).get("extends_chain", [])}
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"principal": TARGET.relative_to(ROOT).as_posix(), "insumos_trocados": 8, "mantidos_da_v16": kept}, ensure_ascii=False))


if __name__ == "__main__":
    main()
