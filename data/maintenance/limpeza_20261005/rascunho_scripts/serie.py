"""Série contábil v10g em torno de datas: python serie.py CID AAAA-MM-DD AAAA-MM-DD [CID ...]"""
import sys
import pandas as pd
import polars as pl

V10G = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data\exports\v10g_20261003\painel_fundamentos.parquet"
a = sys.argv[1:]
ids = [a[i] for i in range(0, len(a), 3)]
v = (pl.scan_parquet(V10G).filter(pl.col("company_id").is_in(ids))
     .select(["company_id", "name", "reference_date", "observation_document", "document_type", "filing_version", "knowledge_date", "assets",
              "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]).collect().to_pandas())
pd.set_option("display.width", 250)
for i in range(0, len(a), 3):
    cid, x, y = a[i], a[i + 1], a[i + 2]
    g = v[(v.company_id == cid) & (v.reference_date.astype(str) >= x) & (v.reference_date.astype(str) <= y)].sort_values("reference_date").copy()
    for c in ["assets", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]:
        g[c] = (g[c].astype(float) / 1e6).round(1)
    print(cid, g["name"].iloc[0] if len(g) else "")
    print(g.drop(columns=["company_id", "name"]).to_string(index=False))
