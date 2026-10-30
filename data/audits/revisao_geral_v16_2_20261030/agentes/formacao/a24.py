import polars as pl
pl.Config.set_tbl_rows(30); pl.Config.set_tbl_cols(16); pl.Config.set_tbl_width_chars(220); pl.Config.set_fmt_str_lengths(14)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
f=pl.read_parquet(T+r"\f.parquet")
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","me_documental","mktcap_serie_v2","q_ON","q_PN","q_PNA","q_PNB","q_PN_total","me_ON","me_PN","me_PNA","p_PN","p_PNA","preco_mais_liquida","pn_sem_divisao_publicada").collect()
c=f.filter(pl.col("ticker")=="SHUL4")["company_id"].unique().to_list()
print(cap.filter(pl.col("company_id").is_in(c)&pl.col("ano_mes").is_in(["2013-06","2021-12","2025-12"])).sort("ano_mes").drop("company_id"))
# structural: rows where me_documental / (me_ON+q_PN_total*p) ~ only ON
x=cap.with_columns(((pl.col("q_ON").fill_null(0)+pl.col("q_PN_total").fill_null(0))*pl.col("preco_mais_liquida")).alias("mq"))
y=f.filter(pl.col("provider_symbol").is_not_null()).with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(x,on=["company_id","ano_mes"])
z=y.filter(pl.col("share_class").str.starts_with("PN")&(pl.col("q_PN_total").fill_null(0)==0)&(pl.col("q_PN").fill_null(0)==0)&(pl.col("q_PNA").fill_null(0)==0)&(pl.col("q_PNB").fill_null(0)==0))
print("selected PN class but zero PN quantity:",z.height,z["company_id"].n_unique()); print(z.group_by("ticker").agg(pl.len(),(pl.col("market_value")/pl.col("mktcap_serie_v2")).median().alias("ratio"),pl.col("formation_date").min().alias("d0"),pl.col("formation_date").max().alias("d1")).sort("len",descending=True).head(20))
