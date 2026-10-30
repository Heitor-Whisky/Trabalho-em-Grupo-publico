import polars as pl, json, os, re, sys, datetime as dt
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(200); pl.Config.set_fmt_str_lengths(26)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null()&pl.col("market_value").is_not_null())
q=["q_ON","q_PN","q_PNA","q_PNB","q_PNC","q_PND"]; p=["p_ON","p_PN","p_PNA","p_PNB","p_PNC","p_PND"]
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select(["company_id","ano_mes","d","me_documental","mktcap_serie_v2","preco_mais_liquida","q_PN_total","tipo_doc_ON","ref_ON"]+q+p).collect()
for t,a,b in [("GMAT3","2023-07","2023-11"),("EALT4","2018-11","2019-01"),("RNEW11","2016-12","2017-04")]:
    cid=f.filter(pl.col("ticker")==t).select("company_id").unique().to_series().to_list()
    print(t); print(cap.filter(pl.col("company_id").is_in(cid)&pl.col("ano_mes").is_between(pl.lit(a),pl.lit(b))).sort("ano_mes").select("ano_mes","me_documental","mktcap_serie_v2","preco_mais_liquida","q_ON","q_PN","q_PNA","q_PNB","p_ON","p_PN","p_PNA","p_PNB","tipo_doc_ON","ref_ON"))
x=f.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(cap,on=["company_id","ano_mes"],how="left")
x=x.with_columns(pl.sum_horizontal([pl.col(c).fill_null(0) for c in q]).alias("Q")).with_columns((pl.col("Q")*pl.col("preco_mais_liquida")).alias("mestar"),pl.sum_horizontal([pl.col(c).is_not_null().cast(pl.Int8) for c in p]).alias("npx"),pl.concat_list([pl.col(c) for c in p]).list.drop_nulls().alias("ps"))
x=x.with_columns((pl.col("market_value")/pl.col("mestar")).alias("r"), (pl.col("ps").list.max()/pl.col("ps").list.min()).alias("pspread"))
x=x.sort("company_id","formation_date").with_columns(*[pl.col(c).shift(1).over("company_id").alias("l_"+c) for c in ["market_value","mestar","formation_date","return_yahoo_adj_3m","npx","p_ON"]])
y=x.filter(((pl.col("formation_date")-pl.col("l_formation_date")).dt.total_days()<=93)&pl.col("l_return_yahoo_adj_3m").is_not_null()).with_columns(((pl.col("market_value")/pl.col("l_market_value")).log()-(1+pl.col("l_return_yahoo_adj_3m")).log()).alias("g"),((pl.col("mestar")/pl.col("l_mestar")).log()-(1+pl.col("l_return_yahoo_adj_3m")).log()).alias("gs"))
print(y.height)
print("class price spread>1.5:",x.filter(pl.col("pspread")>1.5).height,">2:",x.filter(pl.col("pspread")>2).height,"cos",x.filter(pl.col("pspread")>2)["company_id"].n_unique(),"of",x.height,"rows; multi-class",x.filter(pl.col("npx")>=2).height)
print("ME/ME* >1.4 or <0.7:",x.filter((pl.col("r")>1.4)|(pl.col("r")<0.7)).height)
d=y.filter((pl.col("g").abs()>0.4)&(pl.col("gs").abs()<0.2))
print("jumps only due to class price",d.height,d["company_id"].n_unique())
print(d.sort(pl.col("g").abs(),descending=True).select("ticker","formation_date","l_market_value","market_value","g","gs","p_ON","l_p_ON","p_PN","preco_mais_liquida").head(24))
print("flip in thin price availability (npx changes) with |g|>.4", d.filter(pl.col("npx")!=pl.col("l_npx")).height)
# stale: spread rows by ticker
print(x.filter(pl.col("pspread")>2).group_by("company_id").agg(pl.len(),pl.col("ticker").last(),pl.col("pspread").median().alias("med")).sort("len",descending=True).head(14))
# base impact
b=pl.scan_parquet(B).select("company_id","formation_date","complete_mercado").collect().with_columns(pl.col("formation_date").cast(pl.Date))
print("in base / mercado",d.join(b,on=["company_id","formation_date"]).height,d.join(b.filter(pl.col("complete_mercado")),on=["company_id","formation_date"]).height)
# docs wrong multiple: excursion in Q (share count)
z=x.with_columns(pl.col("Q").shift(1).over("company_id").alias("Q1"),pl.col("Q").shift(-1).over("company_id").alias("Q2"))
e=z.filter(((pl.col("Q")/pl.col("Q1")).log().abs()>0.5)&((pl.col("Q")/pl.col("Q2")).log().abs()>0.5)&((pl.col("Q1")/pl.col("Q2")).log().abs()<0.2))
print("share count excursions at formation dates",e.height); print(e.select("ticker","formation_date","Q1","Q","Q2","market_value","mktcap_serie_v2","tipo_doc_ON","ref_ON"))
