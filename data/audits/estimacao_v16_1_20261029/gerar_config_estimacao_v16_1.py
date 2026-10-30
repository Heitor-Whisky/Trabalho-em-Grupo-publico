"""Configuração da estimação v16.1: examples/estimate_v16_1.json, a da v16 (examples/estimate_v16.json) com a base v16.1.

Executar da raiz: python data/audits/estimacao_v16_1_20261029/gerar_config_estimacao_v16_1.py
e depois: python -m marketdata estimate examples/estimate_v16_1.json
Muda, em relação à v16: a base (data/exports/mestrado_didatico_v16_1_20261029), a saída (data/audits/estimacao_v16_1_20261029/v16_1) e
as variantes de limiar (as da formação v16.1). Amostras (inclusive sem_novas_v16), especificação principal, conjuntos, mínimos, corte do
teste, semente e réplicas do bootstrap são os da v16.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
SOURCE = ROOT / "examples/estimate_v16.json"
TARGET = ROOT / "examples/estimate_v16_1.json"
OLD_F, NEW_F = "../data/audits/formacao_v16_20261028/", "../data/audits/formacao_v16_1_20261029/"


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    if cfg["base"] != "../data/exports/mestrado_didatico_v16_20261028":
        raise SystemExit(f"base da v16 inesperada: {cfg['base']}")
    cfg["base"] = "../data/exports/mestrado_didatico_v16_1_20261029"
    cfg["output"] = "../data/audits/estimacao_v16_1_20261029/v16_1"
    limiares = cfg["grid"]["variants"]["limiares"]
    if not all(v.startswith(OLD_F) for v in limiares.values()):
        raise SystemExit("variantes de limiar fora da formação v16")
    cfg["grid"]["variants"]["limiares"] = {k: NEW_F + v[len(OLD_F):] for k, v in limiares.items()}
    cfg["flattened_from"] = {"descricao": "Estimação v16.1: a da v16 (examples/estimate_v16.json) com a base v16.1 e as variantes de limiar "
                                          "da formação v16.1.", "configuracao": SOURCE.name, "scripts": cfg["flattened_from"]["scripts"]}
    missing = [v for v in cfg["grid"]["variants"]["limiares"].values() if not (TARGET.parent / v).resolve().exists()]
    if missing:
        raise SystemExit(f"variantes ausentes: {missing}")
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"configuracao": TARGET.relative_to(ROOT).as_posix(), "base": cfg["base"], "saida": cfg["output"],
                      "amostras_grade": len(cfg["grid"]["samples"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
