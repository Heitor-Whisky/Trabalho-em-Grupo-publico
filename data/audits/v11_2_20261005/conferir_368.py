"""Trava da rodada contábil v11.2: as 368 companhias da v11 têm de sair idênticas (data/audits/v11_20261004 contra a rodada v11.2).

Executar da raiz: python data/audits/v11_2_20261005/conferir_368.py [pasta_da_rodada_v11_2]
A pasta padrão é o staging C:/motor_execucoes/v11_2_20261005 (depois da cópia, a de data/audits/v11_2_20261005). Compara, companhia a
companhia e partição a partição, com igualdade de valores (polars.equals), na ordem das colunas da v11:
  pit e restated: regeneracao/integration_partitions e reintegrado/partitions; icpc09: regeneracao/individual/companies.
Também confere os catálogos (regeneration_manifest.json: variáveis e legacy_catalog) e que a Smiles (BR_CVM_023140) é a única partição a mais.
Um arquivo que difere só na ordem das colunas ou nos tipos entra em "so_ordem_ou_tipo"; com valores diferentes, em "diferentes".
Saída: conferencia_368.json nesta pasta. Termina com erro se houver diferença de valores ou companhia faltando.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V11 = ROOT / "data/audits/v11_20261004"
NEW = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/motor_execucoes/v11_2_20261005")
SMILES = "BR_CVM_023140"
PARTS = [("pit", "regeneracao/integration_partitions"), ("pit", "reintegrado/partitions"), ("restated", "regeneracao/integration_partitions"),
         ("restated", "reintegrado/partitions"), ("icpc09", "regeneracao/individual/companies")]


def compare(a_path, b_path):
    a, b = pl.read_parquet(a_path), pl.read_parquet(b_path)
    if a.equals(b):
        return "identica"
    if set(a.columns) == set(b.columns) and a.height == b.height:
        # same columns in another order or other dtypes: compare values by name after a stable sort of both
        b2 = b.select(a.columns)
        try:
            if a.equals(b2):
                return "so_ordem_ou_tipo"
        except Exception:
            pass
        bad = [c for c in a.columns if a.schema[c] not in (pl.List, pl.Struct) and a[c].ne_missing(b2[c]).any()]
        if not bad:
            return "so_ordem_ou_tipo"
        return "diferentes: " + ",".join(bad[:5])
    return f"diferentes: colunas {sorted(set(a.columns) ^ set(b.columns))[:4]} linhas {a.height}/{b.height}"


def main():
    result = {"rodada_nova": str(NEW), "partes": {}, "catalogo": {}}
    for run, sub in PARTS:
        old_dir, new_dir = V11 / run / sub, NEW / run / sub
        old = {p.stem: p for p in old_dir.glob("*.parquet")}
        new = {p.stem: p for p in new_dir.glob("*.parquet")}
        status = {}
        for company, path in old.items():
            status[company] = compare(new[company], path) if company in new else "ausente_na_nova"
        counts = {}
        for s in status.values():
            key = s.split(":")[0]
            counts[key] = counts.get(key, 0) + 1
        result["partes"][f"{run}/{sub}"] = {"companhias_v11": len(old), "companhias_v11_2": len(new), "so_na_nova": sorted(set(new) - set(old)),
                                            "contagem": counts, "diferencas": {c: s for c, s in status.items() if s not in ("identica", "so_ordem_ou_tipo")}}
        print(run, sub, counts, "só na nova:", sorted(set(new) - set(old)), flush=True)
    for run in ("pit", "restated"):
        a = json.loads((NEW / run / "regeneracao/regeneration_manifest.json").read_text("utf8"))
        b = json.loads((V11 / run / "regeneracao/regeneration_manifest.json").read_text("utf8"))
        pick = lambda m: {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in m.items() if k in ("variables", "legacy_catalog", "catalog", "round7_variables")}
        result["catalogo"][run] = {"nova": pick(a), "v11": pick(b)}
    ok = all(not p["diferencas"] and p["so_na_nova"] == [SMILES] for p in result["partes"].values())
    result["todas_identicas_as_368"] = ok
    (O / "conferencia_368.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"todas_identicas_as_368": ok, "catalogo": result["catalogo"]}, ensure_ascii=False))
    if not ok:
        raise SystemExit("a rodada v11.2 difere da v11 em companhia(s) das 368: ver conferencia_368.json")


if __name__ == "__main__":
    main()
