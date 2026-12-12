"""Conferência do manifesto de integridade da entrega v15 depois do .gitattributes da v15.1 (consistência da entrega).

Executar da raiz: python data/audits/didatico_v15_1_20261026/conferir_manifesto_v15.py
A auditoria independente da v15 achou dicionario.csv e sensibilidade.csv divergentes do manifesto (manifesto_conferido.csv). A causa era só o
fim de linha: o checkout do git (core.autocrlf) os regravou com CRLF. Com data/** -text, os bytes originais voltam; este script confere
de novo, pelo mesmo verificador do selo da v15.1, todas as saídas e insumos registrados no manifesto da base v15 e o do painel v15.
Saída: manifesto_v15_conferido.json nesta pasta.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("selar_v15_1", O / "selar_entrega_v15_1.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)
BASE, PANEL = ROOT / "data/exports/mestrado_didatico_v15_20261025", ROOT / "data/exports/v15_20261024"


def main():
    base = json.loads((BASE / "manifest.json").read_text("utf8"))
    panel = json.loads((PANEL / "manifest.json").read_text("utf8"))
    res = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE), "painel": S.check(panel["files"], PANEL)}
    res["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in res.values())
    res["apontados_pela_auditoria"] = {f: (f in base["outputs"] and f not in res["base_saidas"]["divergentes"]) for f in ("dicionario.csv", "sensibilidade.csv")}
    (O / "manifesto_v15_conferido.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
