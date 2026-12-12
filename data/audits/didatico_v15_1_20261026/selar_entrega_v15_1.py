"""Selo da entrega v15.1: último passo da cadeia (resposta à auditoria independente da v15, item da consistência da entrega).

Executar da raiz, depois de todos os passos da base: python data/audits/didatico_v15_1_20261026/selar_entrega_v15_1.py
Confere, byte a byte, cada arquivo registrado nos manifestos de integridade da entrega v15.1 contra o sha256 registrado:
- base (data/exports/mestrado_didatico_v15_1_20261026/manifest.json): insumos e saídas;
- painel (data/exports/v15_1_20261026/manifest.json): arquivos da entrega;
- formação (data/audits/formacao_v15_1_20261026/resultado/manifest.json) quando registra arquivos.
Na v15, dicionario.csv e sensibilidade.csv divergiam do manifesto só pelo fim de linha: um checkout do git (core.autocrlf) os regravou com
CRLF. O .gitattributes da raiz marca data/** como -text desde a v15.1. Nenhum passo da cadeia escreve na entrega depois deste.
Saída: selo_v15_1.json (por manifesto: conferidos, divergentes, ausentes). Falha se algum divergir ou faltar.
"""
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v15_1_20261026"
PANEL = ROOT / "data/exports/v15_1_20261026"
FORMATION = ROOT / "data/audits/formacao_v15_1_20261026/resultado"


def check(entries, folder):
    out = {"conferidos": 0, "divergentes": [], "ausentes": []}
    for name, expected in entries.items():
        p = Path(name) if Path(name).is_absolute() else folder / name
        if not p.exists():
            out["ausentes"].append(name)
        elif compute_file_sha256(p) != expected:
            out["divergentes"].append(name)
        else:
            out["conferidos"] += 1
    return out


def main():
    base = json.loads((BASE / "manifest.json").read_text("utf8"))
    panel = json.loads((PANEL / "manifest.json").read_text("utf8"))
    result = {"base_saidas": check(base["outputs"], BASE), "base_insumos": check(base["inputs"], BASE),
              "painel": check(panel["files"], PANEL)}
    fm = FORMATION / "manifest.json"
    if fm.exists():
        f = json.loads(fm.read_text("utf8"))
        files = f.get("outputs") or f.get("files")
        if isinstance(files, dict):
            result["formacao"] = check(files, FORMATION)
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values() if isinstance(v, dict))
    # files of the base delivery written after its manifest (the Gretl script, the LEIA_ME): their sha256 recorded here
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v15_1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (len(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v15_1.json)")


if __name__ == "__main__":
    main()
