"""Selo da entrega v16.2: depois da planilha e, de novo, depois do LEIA_ME da entrega.

Executar da raiz: python data/audits/didatico_v16_2_20261030/selar_entrega_v16_2.py
Confere, byte a byte, cada arquivo registrado nos manifestos contra o sha256 registrado, com o verificador do selo da v15.1:
- base v16.2 (data/exports/mestrado_didatico_v16_2_20261030/manifest.json): insumos (entre eles a formação v16.2) e saídas;
- formação v16.2 (resultado/manifest.json, inputs): os insumos da formação;
- estimação v16.2 (data/audits/estimacao_v16_2_20261030/v16_2/manifest.json, do módulo marketdata/estimation): as saídas da grade, das mesmas
  observações e das análises e a base estimada; os previsoes*.parquet, fora do git, só quando existem (ausentes num clone, sem falha);
- painel contábil v16.2 (data/exports/v16_2_20261030/manifest.json, files);
- preservadas: base v16.1 (saídas), painel v16.1 e capitalização v15.3 (origem e saídas).
Registra o sha256 dos arquivos da entrega escritos depois do manifesto (abrir_no_gretl.inp, calendario_gretl.csv e o LEIA_ME).
Saída: selo_v16_2.json nesta pasta. Falha se algum arquivo divergir ou faltar.
"""
import json
from pathlib import Path

from _v16_2 import ROOT, O, load as load_module
from marketdata.utils.files import compute_file_sha256

S = load_module("data/audits/didatico_v15_1_20261026/selar_entrega_v15_1.py")
BASE = ROOT / "data/exports/mestrado_didatico_v16_2_20261030"
PREVIOUS = ROOT / "data/exports/mestrado_didatico_v16_1_20261029"
FORMATION = ROOT / "data/audits/formacao_v16_2_20261030/resultado"
EST = ROOT / "data/audits/estimacao_v16_2_20261030/v16_2"
CAP = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
PANEL = ROOT / "data/exports/v16_2_20261030"
PANEL_PREVIOUS = ROOT / "data/exports/v16_1_20261029"


def estimated_base(entries):
    """The module records the base folder (absolute, as resolved on this machine) and the sha256 of its base_principal.parquet."""
    return S.check({(BASE / "base_principal.parquet").as_posix(): v for k, v in entries.items() if Path(k).name == BASE.name}
                   | {k: v for k, v in entries.items() if Path(k).name != BASE.name}, ROOT)


def main():
    load = lambda p: json.loads(p.read_text("utf8"))
    base, previous, formation = load(BASE / "manifest.json"), load(PREVIOUS / "manifest.json"), load(FORMATION / "manifest.json")
    est, cap, panel, panel_previous = load(EST / "manifest.json"), load(CAP / "manifest.json"), load(PANEL / "manifest.json"), load(PANEL_PREVIOUS / "manifest.json")
    optional = {k for k in est["outputs"] if Path(k).name.startswith("previsoes")}
    est_out = {k: v for k, v in est["outputs"].items() if k not in optional or (EST / k).exists()}
    result = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE),
              "formacao_v16_2_insumos": S.check(formation["inputs"], ROOT),
              "estimacao_v16_2": S.check(est_out, EST), "estimacao_v16_2_base": estimated_base(est["base"]),
              "painel_v16_2": S.check(panel["files"], PANEL),
              "base_v16_1_saidas": S.check(previous["outputs"], PREVIOUS), "painel_v16_1": S.check(panel_previous["files"], PANEL_PREVIOUS),
              "capitalizacao_v15_3_saidas": S.check(cap["saida_sha256"], CAP), "capitalizacao_v15_3_origem": S.check(cap["origem"], ROOT)}
    result["previsoes_fora_do_git_ausentes"] = sorted(k for k in optional if not (EST / k).exists())
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values() if isinstance(v, dict))
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v16_2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (sorted(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v16_2.json)")


if __name__ == "__main__":
    main()
