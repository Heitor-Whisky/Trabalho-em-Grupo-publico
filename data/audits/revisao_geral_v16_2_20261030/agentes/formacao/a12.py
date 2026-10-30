import polars as pl, json, os, re, sys
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(40)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
b=pl.scan_parquet(F).select("company_id","formation_date","ticker","equity","equity_total","assets").collect()
print(b.select(pl.col("equity").is_null().sum().alias("eqn"),pl.col("equity_total").is_null().sum().alias("etn")))
b2=b.filter(pl.col("equity").is_not_null()&pl.col("equity_total").is_not_null()).with_columns((pl.col("equity")/pl.col("equity_total")).alias("r"))
print(b2.select((pl.col("r")==1).mean().alias("eq"),pl.col("r").quantile(.01).alias("p1"),pl.col("r").quantile(.1).alias("p10"),pl.col("r").median().alias("p50"),pl.col("r").quantile(.99).alias("p99")))
print(b2.filter(pl.col("r")!=1).sort("r").head(8)); 
vol=pl.scan_parquet(R+r"\audits\formacao_v16_20261028\volumes_liquidez_v16.parquet")
print(vol.group_by("bdi_code").agg(pl.len()).collect())
print(vol.filter(pl.col("provider_symbol").is_in(["CTAX3.SA","TIMS3.SA","CAMB3.SA"])).group_by("provider_symbol","source_ticker").agg(pl.len(),pl.col("date").min().alias("d0"),pl.col("date").max().alias("d1")).collect())
c=pl.read_csv(R+r"\audits\formacao_v16_20261028\candidatos_v16.csv",infer_schema_length=0)
print(c.filter(pl.col("company_id").is_in(["BR_CVM_019100"])).select("ticker","share_class","valid_from","valid_to","provider_symbol","predecessor_ticker","price_source"))
yp=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("provider_symbol")=="CTAX3.SA").select("date","close","adjusted_close","volume").collect()
print(yp.height,yp["date"].min(),yp["date"].max(), yp.filter(pl.col("volume")>0).group_by(pl.col("date").dt.year()).len().sort("date"))
f=pl.read_parquet(T+r"\f.parquet")
print(f.filter(pl.col("company_id")=="BR_CVM_019100").select("formation_date","ticker","share_class","provider_symbol","presence","return_status_3m").filter(pl.col("provider_symbol").is_not_null()).sort("formation_date").tail(20))
