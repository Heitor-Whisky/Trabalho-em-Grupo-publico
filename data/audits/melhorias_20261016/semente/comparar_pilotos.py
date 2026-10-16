"""Compara as saídas dos pilotos de regeneração com PYTHONHASHSEED 0 e 12345 (lancar_pilotos.py) e as da rodada oficial v11.2.

Executar da raiz: python data/audits/melhorias_20261016/semente/comparar_pilotos.py [--apagar-staging]
Compara cada Parquet das duas saídas (igualdade exata, com e sem ordenar as linhas). Para as 4 companhias do piloto, compara também
as partições de integração com as da rodada oficial v11.2 (data/audits/v11_2_20261005/pit/regeneracao/integration_partitions).
Grava comparacao_pilotos.json nesta pasta. Com --apagar-staging, remove C:/motor_execucoes/semente_* depois (sem seguir junções).
"""
import json
import os
import shutil
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
A, B = STAGING / "semente_0/pit/regeneracao", STAGING / "semente_12345/pit/regeneracao"
OFFICIAL = ROOT / "data/audits/v11_2_20261005/pit/regeneracao/integration_partitions"


def same(a, b):
    x, y = pl.read_parquet(a), pl.read_parquet(b)
    if x.equals(y):
        return "identica"
    if x.columns == y.columns and x.height == y.height:
        cols = [c for c in x.columns if not x.schema[c].is_nested()]
        if cols and x.sort(cols).equals(y.sort(cols)):
            return "mesmas_linhas_em_outra_ordem"
    return "diferente"


def main():
    files = sorted(p.relative_to(A) for p in A.rglob("*.parquet"))
    result = {"arquivos": len(files), "semente_0_vs_12345": {}, "piloto_vs_oficial": {}}
    for rel in files:
        result["semente_0_vs_12345"][rel.as_posix()] = same(A / rel, B / rel) if (B / rel).exists() else "ausente"
    for p in sorted((A / "integration_partitions").glob("*.parquet")):
        if (OFFICIAL / p.name).exists():
            result["piloto_vs_oficial"][p.name] = same(p, OFFICIAL / p.name)
    counts = {}
    for v in result["semente_0_vs_12345"].values():
        counts[v] = counts.get(v, 0) + 1
    result["resumo_sementes"] = counts
    (HERE / "comparacao_pilotos.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "semente_0_vs_12345"}, ensure_ascii=False, indent=1))
    print({k: v for k, v in result["semente_0_vs_12345"].items() if v != "identica"})
    if "--apagar-staging" in sys.argv:
        for d in STAGING.glob("semente_*"):
            if any(os.path.isjunction(os.path.join(a, x)) or os.path.islink(os.path.join(a, x)) for a, ds, _ in os.walk(d) for x in ds):
                raise SystemExit(f"junção em {d}: não removo")
            shutil.rmtree(d)
            print("removido", d)


if __name__ == "__main__":
    main()
