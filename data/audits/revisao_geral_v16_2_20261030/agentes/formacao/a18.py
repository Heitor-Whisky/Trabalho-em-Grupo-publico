import polars as pl, json, os, re, sys, datetime as dt
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(30)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null()&pl.col("market_value").is_not_null())
s=f.sort("company_id","formation_date").with_columns(pl.col("market_value").shift(1).over("company_id").alias("pm"),pl.col("market_value").shift(-1).over("company_id").alias("nm"),pl.col("formation_date").shift(1).over("company_id").alias("pf"),pl.col("formation_date").shift(-1).over("company_id").alias("nf"),pl.col("return_yahoo_adj_3m").shift(1).over("company_id").alias("pr"))
s=s.with_columns(((pl.col("market_value")/pl.col("pm")).log()-(1+pl.col("pr")).log()).alias("g0"),((pl.col("nm")/pl.col("market_value")).log()-(1+pl.col("return_yahoo_adj_3m")).log()).alias("g1"))
v=s.filter(((pl.col("g0")*pl.col("g1"))<0)&(pl.col("g0").abs()>0.6)&(pl.col("g1").abs()>0.6)&((pl.col("formation_date")-pl.col("pf")).dt.total_days()<=93)&((pl.col("nf")-pl.col("formation_date")).dt.total_days()<=93))
print("one-quarter excursions",v.height); print(v.sort(pl.col("g0").abs(),descending=True).select("ticker","formation_date","pm","market_value","nm","g0","g1"))
cols=["company_id","ano_mes","d","me_documental","mktcap_serie_v2","q_ON","q_PN","q_PN_total","p_ON","p_PN","me_ON","me_PN","preco_mais_liquida","doc_ON","tipo_doc_ON","ref_ON","pub_ON","n_eventos_ON","n_fluxos_ON","estado_ON","emitidas_ON","tes_ON","circ_ON"]
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select(cols).collect()
cid=f.filter(pl.col("ticker").is_in(["GMAT3"])).select("company_id").unique().to_series().to_list()
print(cap.filter(pl.col("company_id").is_in(cid)&pl.col("ano_mes").is_between(pl.lit("2023-06"),pl.lit("2023-12"))).sort("ano_mes").drop("company_id"))
for t,a,b in [("EALT4","2018-09","2019-03"),("RNEW11","2016-12","2017-06"),("TELB4","2017-12","2018-06"),("DOTZ3","2022-12","2023-06"),("EUCA4","2019-09","2020-03"),("DOHL4","2022-03","2022-09"),("EMAE4","2025-06","2025-12")]:
    cid=f.filter(pl.col("ticker")==t).select("company_id").unique().to_series().to_list()
    print(t); print(cap.filter(pl.col("company_id").is_in(cid)&pl.col("ano_mes").is_between(pl.lit(a),pl.lit(b))).sort("ano_mes").drop("company_id","doc_ON"))
