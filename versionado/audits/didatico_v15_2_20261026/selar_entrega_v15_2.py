"""Selo da entrega v15.2: último passo da cadeia (rodar_base_v15_2.sh) e, de novo, depois do LEIA_ME da entrega.

Executar da raiz: python data/audits/didatico_v15_2_20261026/selar_entrega_v15_2.py
Confere, byte a byte, cada arquivo registrado nos manifestos contra o sha256 registrado, com o verificador do selo da v15.1:
- base v15.2 (data/exports/mestrado_didatico_v15_2_20261026/manifest.json): insumos e saídas;
- painel v15.1 (data/exports/v15_1_20261026/manifest.json), que a v15.2 usa sem mudança.
Registra o sha256 dos arquivos da entrega escritos depois do manifesto (abrir_no_gretl.inp, calendario_gretl.csv e o LEIA_ME).
Saída: selo_v15_2.json nesta pasta. Falha se algum arquivo divergir ou faltar.
"""
import importlib.util
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("selar_v15_1", ROOT / "data/audits/didatico_v15_1_20261026/selar_entrega_v15_1.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)
BASE = ROOT / "data/exports/mestrado_didatico_v15_2_20261026"
PANEL = ROOT / "data/exports/v15_1_20261026"


def main():
    base = json.loads((BASE / "manifest.json").read_text("utf8"))
    panel = json.loads((PANEL / "manifest.json").read_text("utf8"))
    result = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE), "painel_v15_1": S.check(panel["files"], PANEL)}
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values())
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v15_2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (sorted(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v15_2.json)")


if __name__ == "__main__":
    main()
