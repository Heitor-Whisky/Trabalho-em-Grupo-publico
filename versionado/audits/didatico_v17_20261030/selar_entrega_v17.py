"""Selo da entrega v17: depois da planilha e, de novo, depois do LEIA_ME da entrega.

Executar da raiz: python data/audits/didatico_v17_20261030/selar_entrega_v17.py
Confere, byte a byte, cada arquivo registrado nos manifestos contra o sha256 registrado, com o verificador do selo da v15.1:
- base v17 e a base paralela do FCO antes da ponte: insumos e saídas;
- formação v17 (resultado/manifest.json, inputs): os insumos da formação;
- estimação v17 (data/audits/estimacao_v17_20261030/v17/manifest.json): as saídas da grade, das mesmas observações e das análises e a base estimada; os previsoes*.parquet, fora do
  git, só quando existem;
- painel contábil v17 (data/exports/v17_20261030/manifest.json, files);
- capitalização v17: origem, decisões, saídas;
- preservadas: base e painel v16.2.
Registra o sha256 dos arquivos da entrega escritos depois do manifesto (abrir_no_gretl.inp, calendario_gretl.csv e o LEIA_ME).
Saída: selo_v17.json nesta pasta. Falha se algum arquivo divergir ou faltar.
"""
import json
from pathlib import Path

from _v17 import BASE, BASE_ANTES_PONTE, BASE_V162, CAPITALIZATION, FORMATION_DIR, O, PANEL, PANEL_V162, ROOT, load as load_module

from marketdata.utils.files import compute_file_sha256

S = load_module("data/audits/didatico_v15_1_20261026/selar_entrega_v15_1.py")
FORMATION = FORMATION_DIR / "resultado"
EST = ROOT / "data/audits/estimacao_v17_20261030/v17"


def estimated_base(entries):
    """The module records the base folder (absolute, as resolved on this machine) and the sha256 of its base_principal.parquet."""
    return S.check({(BASE / "base_principal.parquet").as_posix(): v for k, v in entries.items() if Path(k).name == BASE.name}
                   | {k: v for k, v in entries.items() if Path(k).name != BASE.name}, ROOT)


def main():
    load = lambda p: json.loads(p.read_text("utf8"))
    base, parallel, previous, formation = load(BASE / "manifest.json"), load(BASE_ANTES_PONTE / "manifest.json"), load(BASE_V162 / "manifest.json"), load(FORMATION / "manifest.json")
    est, cap = load(EST / "manifest.json"), load(CAPITALIZATION / "manifest.json")
    panel_dir, panel_previous_dir = PANEL.parent, PANEL_V162.parent
    panel, panel_previous = load(panel_dir / "manifest.json"), load(panel_previous_dir / "manifest.json")
    optional = {k for k in est["outputs"] if Path(k).name.startswith("previsoes")}
    est_out = {k: v for k, v in est["outputs"].items() if k not in optional or (EST / k).exists()}
    result = {"base_saidas": S.check(base["outputs"], BASE), "base_insumos": S.check(base["inputs"], BASE),
              "base_fco_antes_ponte_saidas": S.check(parallel["outputs"], BASE_ANTES_PONTE), "base_fco_antes_ponte_insumos": S.check(parallel["inputs"], BASE_ANTES_PONTE),
              "formacao_v17_insumos": S.check(formation["inputs"], ROOT), "estimacao_v17": S.check(est_out, EST), "estimacao_v17_base": estimated_base(est["base"]),
              "painel_v17": S.check(panel["files"], panel_dir), "capitalizacao_v17_saidas": S.check(cap["saida_sha256"], CAPITALIZATION),
              "capitalizacao_v17_origem": S.check(cap["origem"], ROOT), "capitalizacao_v17_decisoes": S.check(cap["decisoes"], ROOT),
              "base_v16_2_saidas": S.check(previous["outputs"], BASE_V162), "painel_v16_2": S.check(panel_previous["files"], panel_previous_dir)}
    result["previsoes_fora_do_git_ausentes"] = sorted(k for k in optional if not (EST / k).exists())
    result["tudo_conferido"] = all(not v["divergentes"] and not v["ausentes"] for v in result.values() if isinstance(v, dict))
    listed = set(base["outputs"]) | {"manifest.json"}
    result["base_fora_do_manifesto"] = {p.relative_to(BASE).as_posix(): compute_file_sha256(p) for p in sorted(BASE.rglob("*"))
                                        if p.is_file() and p.relative_to(BASE).as_posix() not in listed}
    (O / "selo_v17.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: ({**v, "divergentes": len(v["divergentes"]), "ausentes": len(v["ausentes"])} if isinstance(v, dict) and "conferidos" in v
                          else (sorted(v) if isinstance(v, dict) else v)) for k, v in result.items()}, ensure_ascii=False))
    if not result["tudo_conferido"]:
        raise SystemExit("entrega com arquivo divergente do manifesto (selo_v17.json)")


if __name__ == "__main__":
    main()
