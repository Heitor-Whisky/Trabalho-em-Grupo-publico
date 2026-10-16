"""Trava da base v11.3.1 contra a v11.3: só o dicionário pode mudar, e só nas unidades das cópias winsorizadas e nas marcas por companhia.

Executar da raiz: python data/audits/didatico_v11_3_1_20261016/trava_v11_3_1.py
Compara todas as tabelas Parquet de data/exports/mestrado_didatico_v11_3_1_20261016 com as da v11.3 (igualdade exata), os CSV e os
scripts do Gretl byte a byte; no dicionário, as linhas que mudam têm de ser cópias winsorizadas (unidade igual à da variável original)
ou colunas de company_flags (definição igual à explicação da configuração). Saída: trava_v11_3_1.json na pasta da v11.3.1.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
A = ROOT / "data/exports/mestrado_didatico_v11_3_20261006"
B = ROOT / "data/exports/mestrado_didatico_v11_3_1_20261016"
CFG = json.loads((ROOT / "examples/prepare_didactic_panel_v11_3_1.json").read_text("utf8"))
SKIP = {"manifest.json", "config_used.json", "summary.json",  # carry the method version, paths and hashes
        "abrir_no_gretl.inp"}  # same script with the v11.3.1 header (gerar_abrir_no_gretl_v11_3_1.py); its counts are compared in saida_gretl.txt


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    files = sorted(p.name for p in B.iterdir() if p.is_file() and p.suffix in (".parquet", ".csv", ".inp") and p.name not in SKIP)
    differ = []
    for name in files:
        if name.startswith("dicionario"):
            continue
        if not (A / name).exists():
            differ.append(name + " (só na v11.3.1)")
        elif name.endswith(".parquet"):
            if not pl.read_parquet(A / name).equals(pl.read_parquet(B / name)):
                differ.append(name)
        elif digest(A / name) != digest(B / name):
            differ.append(name)
    missing = sorted(p.name for p in A.iterdir() if p.suffix in (".parquet", ".csv", ".inp") and not (B / p.name).exists() and p.name != "abrir_no_gretl.inp" and not p.name.startswith("trava_"))
    a, b = pl.read_parquet(A / "dicionario.parquet"), pl.read_parquet(B / "dicionario.parquet")
    same_order = a["variable"].to_list() == b["variable"].to_list()
    joined = a.join(b, on="variable", suffix="_novo")
    changed = joined.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_novo")) for c in ["definition", "formula", "unit", "limitation", "gretl_name"]]))
    units = dict(zip(b["variable"], b["unit"]))
    flags = {s["name"]: s.get("explanation", "") for s in CFG.get("company_flags", [])}
    bad = []
    for r in changed.iter_rows(named=True):
        v = r["variable"]
        original = v.replace("_winsor_w25", "").replace("_winsor", "") if "_winsor" in v else None
        ok_winsor = original and r["unit_novo"] == units.get(original) and r["definition"] == r["definition_novo"] and r["formula"] == r["formula_novo"]
        ok_flag = v in flags and r["definition_novo"] == flags[v]
        if not (ok_winsor or ok_flag):
            bad.append(v)
    counts = lambda folder: [l for l in (folder / "saida_gretl.txt").read_text("utf8", errors="replace").splitlines() if "_ROWS=" in l] if (folder / "saida_gretl.txt").is_file() else None
    gretl_same = counts(A) == counts(B) if counts(B) is not None else None
    if gretl_same is False:
        differ.append("saida_gretl.txt (contagens)")
    result = {"tabelas_comparadas": len(files), "gretl_contagens_iguais": gretl_same, "tabelas_diferentes": differ, "faltando_na_v11_3_1": missing, "dicionario_mesma_ordem": same_order,
              "dicionario_linhas_alteradas": changed.height, "dicionario_alteracoes": changed.select("variable", "unit", "unit_novo", "definition", "definition_novo").to_dicts(),
              "dicionario_alteracoes_sem_causa": bad}
    ok = not differ and not missing and same_order and not bad
    result["trava_ok"] = ok
    (B / "trava_v11_3_1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "dicionario_alteracoes"}, ensure_ascii=False, indent=1))
    for r in result["dicionario_alteracoes"]:
        print(" ", r["variable"], "|", r["unit"], "->", r["unit_novo"], "|", (r["definition_novo"] or "")[:70])
    if not ok:
        raise SystemExit("trava v11.3.1: diferença fora do dicionário ou alteração sem causa")


if __name__ == "__main__":
    main()
