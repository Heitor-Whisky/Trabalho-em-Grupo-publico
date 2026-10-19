"""Gera a configuração da base v13: examples/prepare_didactic_panel_v13.json, herdando da v12.4 ("extends").

Executar da raiz, depois da formação v13 e de preparar_metadados_v13.py: python data/audits/didatico_v13_20261018/gerar_config_v13.py
Muda em relação à v12.4:
- insumos: formação v13 (painel contábil v13 e barras mensais comprovadas pela B3), metadados de linhagem v13 (metadados_v13.parquet),
  painel de escala v13 e base anterior v12.4; as marcas por linha continuam as da v12.4 (marcas_v12_4.csv: a formação v13 tem as mesmas
  linhas, pontas e preços);
- diagnostic_labels = "v13": além dos rótulos da v12.4, a etapa de liquidez separada pela causa (no_provider_price_series,
  liquidity_history_incomplete, liquidity_below_threshold), com as mesmas linhas.
Regras de seleção, regressoras, winsorização, cenários e exportação: as da v12.4.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
TARGET = ROOT / "examples/prepare_didactic_panel_v13.json"
F = ROOT / "data/audits/formacao_v13_20261018"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()


def main():
    cfg = {
        "extends": "prepare_didactic_panel_v12_4.json",
        "method_version": "didactic-panel-13",
        "output": "../data/exports/mestrado_didatico_v13_20261018",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "lineage": rel(O / "metadados_v13.parquet"),
            "scale_panel": rel(ROOT / "data/exports/v13_20261018/painel_fundamentos.parquet"),
            "previous_sample": "../data/exports/mestrado_didatico_v12_4_20261018/base_principal.parquet",
        },
        "diagnostic_labels": "v13",
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
