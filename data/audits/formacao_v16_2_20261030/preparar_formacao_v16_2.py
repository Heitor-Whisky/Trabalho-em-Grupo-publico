"""Formação v16.2: a da v16 (data/audits/formacao_v16_20261028/formacao_v16.json) com o painel contábil v16.2, como a v16.1 fez com o
dela.

Executar da raiz, depois do release-panel v16.2: python data/audits/formacao_v16_2_20261030/preparar_formacao_v16_2.py
e depois: python -m marketdata formation data/audits/formacao_v16_2_20261030/formacao_v16_2.json
Muda só inputs.panel (data/exports/v16_2_20261030/painel_fundamentos.parquet). Os demais insumos são os da v16, com os caminhos
relativos refeitos para esta pasta (candidatos, série B3 e volumes da v16 ficam na pasta da formação v16). Saída: formacao_v16_2.json.
"""
import json
import os
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V16 = ROOT / "data/audits/formacao_v16_20261028"
PANEL_V16, PANEL = "../../exports/v16_20261028/painel_fundamentos.parquet", ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"


def rebase(value):
    if isinstance(value, list):
        return [rebase(v) for v in value]
    return Path(os.path.relpath((V16 / value).resolve(), O)).as_posix()


def main():
    cfg = json.loads((V16 / "formacao_v16.json").read_text("utf8"))
    if cfg["inputs"]["panel"] != PANEL_V16:
        raise SystemExit(f"painel da formação v16 inesperado: {cfg['inputs']['panel']}")
    cfg["inputs"] = {k: rebase(v) for k, v in cfg["inputs"].items()}
    cfg["inputs"]["panel"] = Path(os.path.relpath(PANEL, O)).as_posix()
    missing = [v for k, v in cfg["inputs"].items() for x in (v if isinstance(v, list) else [v]) if k != "panel" and not (O / x).exists()]
    if missing:
        raise SystemExit(f"insumos ausentes: {missing}")
    (O / "formacao_v16_2.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"painel": cfg["inputs"]["panel"], "saida": cfg["output"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
