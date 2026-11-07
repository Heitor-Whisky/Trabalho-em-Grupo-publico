"""Compara, caso a caso, as tabelas canônicas, os gráficos brutos e o retorno da biblioteca entre duas pastas de baixar.py."""
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

A, B = Path(sys.argv[1]), Path(sys.argv[2])
VOLATILE = {"obtained_at", "retrieved_at", "snapshot", "snapshot_path", "manifest_path", "path", "file", "sha256", "chart_sha256", "cache_path", "attempt", "folder"}
out = {}
for case in sorted(p.name for p in A.iterdir() if p.is_dir()):
    r = {}
    for table in sorted(p.name for p in (A / case).glob("tabela_*.parquet")):
        a, b = pl.read_parquet(A / case / table), pl.read_parquet(B / case / table)
        drop = [c for c in a.columns if any(v in c for v in VOLATILE)]
        a2, b2 = a.drop(drop, strict=False), b.drop(drop, strict=False)
        same_cols = a2.columns == b2.columns
        equal = same_cols and a2.height == b2.height and a2.equals(b2, null_equal=True)
        r[table] = {"linhas": [a.height, b.height], "colunas_iguais": same_cols, "iguais": equal, "ignoradas": drop}
        if not equal and same_cols and a2.height == b2.height:
            r[table]["colunas_diferentes"] = [c for c in a2.columns if not a2[c].equals(b2[c], null_equal=True)]
    charts = [sorted((A / case).rglob("chart.json")), sorted((B / case).rglob("chart.json"))]
    if charts[0] and charts[1]:
        ca, cb = (json.loads(c[0].read_text("utf8")) for c in charts)
        r["chart_bruto_igual"] = ca == cb
        if ca != cb:
            r["chart_diferencas"] = sorted(k for k in set(ca) | set(cb) if ca.get(k) != cb.get(k))
            r["chart_meta_diferencas"] = sorted(k for k in set(ca.get("meta", {})) | set(cb.get("meta", {})) if ca["meta"].get(k) != cb["meta"].get(k))
    libs = [sorted((A / case).rglob("library_returned.parquet")), sorted((B / case).rglob("library_returned.parquet"))]
    if libs[0] and libs[1]:
        la, lb = pd.read_parquet(libs[0][0]), pd.read_parquet(libs[1][0])
        r["biblioteca"] = {"colunas": [list(la.columns), list(lb.columns)] if list(la.columns) != list(lb.columns) else "iguais",
                           "linhas": [len(la), len(lb)], "valores_iguais": list(la.columns) == list(lb.columns) and la.equals(lb)}
        if not r["biblioteca"]["valores_iguais"] and list(la.columns) == list(lb.columns) and len(la) == len(lb):
            r["biblioteca"]["colunas_diferentes"] = [c for c in la.columns if not la[c].equals(lb[c])]
    out[case] = r
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
