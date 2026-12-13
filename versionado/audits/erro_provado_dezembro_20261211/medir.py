"""Linhas dezembro_formacao que se afastam mais de 2x da linha mensal do mesmo mês (11/12/2026). Só aponta: qual lado está errado pede documento.
Uso: python data/audits/erro_provado_dezembro_20261211/medir.py (da raiz do repositório)."""
from pathlib import Path

import polars as pl

T = Path("data/research/ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet")
t = pl.read_parquet(T)
d = t.filter(pl.col("finalidade") == "dezembro_formacao").select("company_id", "ano_mes", pl.col("me_documental").alias("me_dezembro_formacao"))
m = t.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", pl.col("me_documental").alias("me_mensal"))
j = d.join(m, on=["company_id", "ano_mes"], how="left").with_columns((pl.col("me_dezembro_formacao") / pl.col("me_mensal")).alias("razao"))
x = j.filter((pl.col("me_dezembro_formacao") > 0) & (pl.col("me_mensal") > 0) & ((pl.col("razao") > 2) | (pl.col("razao") < 0.5)))
x.sort("company_id", "ano_mes").write_csv(Path(__file__).with_name("dezembro_x_mensal_fora_de_2x.csv"))
print(f"{d.height} linhas dezembro_formacao; {x.height} fora de 2x da mensal, {x['company_id'].n_unique()} companhias")
