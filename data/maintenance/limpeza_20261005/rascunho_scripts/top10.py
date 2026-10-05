import polars as pl
import pandas as pd

ids = {"BR_CVM_016705": ("2022-12-31", "2026-06-30"), "BR_CVM_011215": ("2016-06-30", "2017-12-31"),
       "BR_CVM_019658": ("2017-03-31", "2018-03-31"), "BR_CVM_003549": ("2020-03-31", "2021-06-30"),
       "BR_CVM_010960": ("2019-06-30", "2020-12-31"), "BR_CVM_022608": ("2013-06-30", "2014-12-31"),
       "BR_CVM_020184": ("2011-12-31", "2013-03-31"), "BR_CVM_022519": ("2010-12-31", "2011-12-31")}
v = (pl.scan_parquet("data/exports/v10g_20261003/painel_fundamentos.parquet").filter(pl.col("company_id").is_in(list(ids)))
     .select(["company_id", "reference_date", "assets", "revenue_ytd_same_doc"]).collect().to_pandas())
for c, (a, b) in ids.items():
    g = v[(v.company_id == c) & (v.reference_date >= a) & (v.reference_date <= b)].sort_values("reference_date")
    print(c, " | ".join(f"{r.reference_date[2:]}:{r.assets/1e6:,.1f}/{(r.revenue_ytd_same_doc if pd.notna(r.revenue_ytd_same_doc) else 0)/1e6:,.1f}" for r in g.itertuples()))
