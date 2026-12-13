"""Gera a configuração da base v15.1: examples/prepare_didactic_panel_v15_1.json (herda da v15).

Executar da raiz, depois da formação v15.1, de preparar_metadados_v15_1.py, montar_marcas_v15_1.py e equivalencia_escopo_b3_v15_1.py:
    python data/audits/didatico_v15_1_20261026/gerar_config_v15_1.py
As regras de seleção, os cenários, as marcas e o dicionário são os da v15. Mudam só os insumos: formação v15.1 (painel v15.1 e corte
estrito dos sinais de mercado), metadados de linhagem v15.1, painel de escala v15.1, base anterior v15, marcas v15.1, documentos do
painel v15.1 e o catálogo da regra B3 refeito sobre o PIT v15.1.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
TARGET = ROOT / "examples/prepare_didactic_panel_v15_1.json"
F = ROOT / "data/audits/formacao_v15_1_20261026"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()


def main():
    cfg = {
        "extends": "prepare_didactic_panel_v15.json",
        "method_version": "didactic-panel-15.1",
        "output": "../data/exports/mestrado_didatico_v15_1_20261026",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "lineage": rel(O / "metadados_v15_1.parquet"),
            "scale_panel": rel(ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v15_20261025/base_principal.parquet",
            "row_flags": rel(O / "marcas_v15_1.csv"),
            "documents": rel(ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"),
            "scope_equivalence": rel(O / "equivalencia_escopo_b3.csv"),
        },
    }
    for k, p in cfg["inputs"].items():
        if not (ROOT / p[3:]).exists():
            raise SystemExit(f"insumo ausente: {k} = {p}")
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT)), "insumos": sorted(cfg["inputs"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
