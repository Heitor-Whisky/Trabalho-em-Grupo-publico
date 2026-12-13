"""Selo da entrega v15.5: último passo da cadeia (cadeia_v15_5.json) e, de novo, depois do LEIA_ME da entrega.

Executar da raiz: python data/audits/didatico_v15_5_20261028/selar_entrega_v15_5.py
Confere, byte a byte, cada arquivo registrado nos manifestos contra o sha256 registrado, com o verificador do selo da v15.1:
- base v15.5 (data/exports/mestrado_didatico_v15_5_20261028/manifest.json): insumos (entre eles a formação v15.5) e saídas;
- formação v15.5 (resultado/manifest.json, inputs): os insumos da formação;
- estimação v15.5 (manifesto_estimacao_v15_5.json): as saídas da grade, das mesmas observações e das análises; os previsoes*.parquet,
  fora do git desde a v15.5, só quando existem (ausentes num clone, sem falha);
- base v15.4 (saídas), preservada; capitalização v15.3 (origem e saídas); painel v15.1.
Registra o sha256 dos arquivos da entrega escritos depois do manifesto (abrir_no_gretl.inp, calendario_gretl.csv e o LEIA_ME).
Saída: selo_v15_5.json nesta pasta. Falha se algum arquivo divergir ou faltar.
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
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
PREVIOUS = ROOT / "data/exports/mestrado_didatico_v15_4_20261028"
FORMATION = ROOT / "data/audits/formacao_v15_5_20261028/resultado"
EST = ROOT / "data/audits/estimacao_v15_5_20261028"
CAP = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
PANEL = ROOT / "data/exports/v15_1_20261026"


def main():
    load = lambda p: json.loads(p.read_text("utf8"))
    base, previous, formation = load(BASE / "manifest.json"), load(PREVIOUS / "manifest.json"), load(FORMATION / "manifest.json")
    est, cap, panel = load(EST / "manifesto_estimacao_v15_5.json"), load(CAP / "manifest.json"), load(PANEL / "manifest.json")
    optional = set(est.get("fora_do_git", []))
    est_out = {k: v for k, v in est["saidas"].items() if k not in optional or (EST / k).exists()}
    result = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE),
              "formacao_v15_5_insumos": S.check(formation["inputs"], ROOT),
              "estimacao_v15_5": S.check(est_out, EST), "estimacao_v15_5_base": S.check(est["base"], ROOT),
              "base_v15_4_saidas": S.check(previous["outputs"], PREVIOUS),
              "capitalizacao_v15_3_saidas": S.check(cap["saida_sha256"], CAP), "capitalizacao_v15_3_origem": S.check(cap["origem"], ROOT),
              "painel_v15_1": S.check(panel["files"], PANEL)}
    result["previsoes_fora_do_git_ausentes"] = sorted(k for k in optional if not (EST / k).exists())
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values() if isinstance(v, dict))
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v15_5.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (sorted(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v15_5.json)")


if __name__ == "__main__":
    main()
