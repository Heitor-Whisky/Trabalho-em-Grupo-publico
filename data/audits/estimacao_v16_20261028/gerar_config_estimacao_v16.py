"""Configuração da estimação v16: examples/estimate_v16.json, a da v15.5 no módulo (examples/estimate_v15_5.json) com a base v16.

Executar da raiz: python data/audits/estimacao_v16_20261028/gerar_config_estimacao_v16.py
e depois: python -m marketdata estimate examples/estimate_v16.json
Muda, em relação à v15.5: a base (data/exports/mestrado_didatico_v16_20261028), a saída (data/audits/estimacao_v16_20261028/v16), as
variantes de limiar (as da formação v16) e a amostra sem_novas_v16 (sem a Rumo Logística) na grade e na comparação de mesma amostra. A
especificação principal (desde_2012, winsorização 1/99, retorno), os conjuntos, os mínimos, o corte do teste (2020-03-31), a semente e as
999 réplicas do bootstrap selvagem são os da v15.5.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
SOURCE = ROOT / "examples/estimate_v15_5.json"
TARGET = ROOT / "examples/estimate_v16.json"
OLD_F, NEW_F = "../data/audits/formacao_v15_5_20261028/", "../data/audits/formacao_v16_20261028/"


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    if cfg["base"] != "../data/exports/mestrado_didatico_v15_5_20261028":
        raise SystemExit(f"base da v15.5 inesperada: {cfg['base']}")
    cfg["base"] = "../data/exports/mestrado_didatico_v16_20261028"
    cfg["output"] = "../data/audits/estimacao_v16_20261028/v16"
    limiares = cfg["grid"]["variants"]["limiares"]
    if not all(v.startswith(OLD_F) for v in limiares.values()):
        raise SystemExit("variantes de limiar fora da formação v15.5")
    cfg["grid"]["variants"]["limiares"] = {k: NEW_F + v[len(OLD_F):] for k, v in limiares.items()}
    for samples in (cfg["grid"]["samples"], cfg["same_sample"]["samples"]):
        if "sem_novas_v16" in samples:
            raise SystemExit("a v15.5 já tem sem_novas_v16")
        samples["sem_novas_v16"] = "new_v16"
    cfg["flattened_from"] = {"descricao": "Estimação v16: a da v15.5 no módulo (examples/estimate_v15_5.json) com a base v16, as variantes de "
                                          "limiar da formação v16 e a amostra sem_novas_v16.", "configuracao": SOURCE.name,
                             "scripts": cfg["flattened_from"]["scripts"]}
    missing = [v for v in cfg["grid"]["variants"]["limiares"].values() if not (TARGET.parent / v).resolve().exists()]
    if missing:
        raise SystemExit(f"variantes ausentes: {missing}")
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"configuracao": TARGET.relative_to(ROOT).as_posix(), "base": cfg["base"], "saida": cfg["output"],
                      "amostras_grade": len(cfg["grid"]["samples"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
