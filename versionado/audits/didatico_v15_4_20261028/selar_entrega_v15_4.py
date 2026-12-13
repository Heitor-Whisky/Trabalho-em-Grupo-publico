"""Selo da entrega v15.4: último passo da cadeia (rodar_base_v15_4.sh) e, de novo, depois do LEIA_ME da entrega.

Executar da raiz: python data/audits/didatico_v15_4_20261028/selar_entrega_v15_4.py
Confere, byte a byte, cada arquivo registrado nos manifestos contra o sha256 registrado, com o verificador do selo da v15.1:
- base v15.4 (data/exports/mestrado_didatico_v15_4_20261028/manifest.json): insumos e saídas;
- base v15.3 (data/exports/mestrado_didatico_v15_3_20261027/manifest.json): saídas, preservadas sem edição;
- formação v15.3 e capitalização v15.3, que a v15.4 usa sem mudança: origens e saídas;
- painel v15.1 (data/exports/v15_1_20261026/manifest.json).
Registra o sha256 dos arquivos da entrega escritos depois do manifesto (abrir_no_gretl.inp, calendario_gretl.csv e o LEIA_ME).
Saída: selo_v15_4.json nesta pasta. Falha se algum arquivo divergir ou faltar.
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
BASE = ROOT / "data/exports/mestrado_didatico_v15_4_20261028"
PREVIOUS = ROOT / "data/exports/mestrado_didatico_v15_3_20261027"
FORMATION = ROOT / "data/audits/formacao_v15_3_20261027/resultado"
CAP = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
PANEL = ROOT / "data/exports/v15_1_20261026"


def main():
    load = lambda p: json.loads(p.read_text("utf8"))
    base, previous = load(BASE / "manifest.json"), load(PREVIOUS / "manifest.json")
    formation, cap, panel = load(FORMATION / "manifest.json"), load(CAP / "manifest.json"), load(PANEL / "manifest.json")
    result = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE),
              "base_v15_3_saidas": S.check(previous["outputs"], PREVIOUS),
              "formacao_v15_3_saida": S.check(formation["saida_sha256"], FORMATION), "formacao_v15_3_origens": S.check(formation["origem"], ROOT),
              "capitalizacao_v15_3_saidas": S.check(cap["saida_sha256"], CAP), "capitalizacao_v15_3_origem": S.check(cap["origem"], ROOT),
              "painel_v15_1": S.check(panel["files"], PANEL)}
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values())
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v15_4.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (sorted(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v15_4.json)")


if __name__ == "__main__":
    main()
