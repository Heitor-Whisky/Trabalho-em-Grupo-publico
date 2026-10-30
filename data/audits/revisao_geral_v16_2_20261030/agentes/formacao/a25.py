import polars as pl
pl.Config.set_tbl_rows(30); pl.Config.set_tbl_cols(16); pl.Config.set_tbl_width_chars(200); pl.Config.set_fmt_str_lengths(16)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","me_documental","me_reconstruida","mktcap_serie_v2","q_ON","q_PN_total","me_ON","preco_mais_liquida","pn_sem_divisao_publicada","classe_pn_fora_do_conjunto","estado_ON","estado_PN","estimada_PN").collect()
y=f.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(cap,on=["company_id","ano_mes"])
z=y.filter((pl.col("q_PN_total").fill_null(0)>0)&((pl.col("me_documental")/pl.col("me_ON")-1).abs()<0.005)&(pl.col("q_PN_total")/pl.col("q_ON")>0.05))
b=pl.scan_parquet(B).select("company_id","formation_date","complete_mercado","bm").collect().with_columns(pl.col("formation_date").cast(pl.Date))
z2=z.join(b,on=["company_id","formation_date"],how="left",coalesce=True)
print(z.height,z["company_id"].n_unique(),"base",z2.filter(pl.col("complete_mercado").is_not_null()).height,"mercado",z2.filter(pl.col("complete_mercado").fill_null(False)).height)
print(z2.group_by("company_id").agg(pl.len(),pl.col("ticker").last(),(pl.col("market_value")/pl.col("mktcap_serie_v2")).median().alias("ratio_serie"),((pl.col("q_ON")+pl.col("q_PN_total"))*pl.col("preco_mais_liquida")/pl.col("market_value")).median().alias("full_over_me"),pl.col("formation_date").min().alias("d0"),pl.col("formation_date").max().alias("d1"),pl.col("pn_sem_divisao_publicada").mean().alias("sd"),pl.col("classe_pn_fora_do_conjunto").is_not_null().mean().alias("fora")).sort("len",descending=True).head(25))
print(z2.filter(pl.col("ticker")=="SHUL4").select("ano_mes","estado_ON","estado_PN","estimada_PN","me_reconstruida","me_documental","classe_pn_fora_do_conjunto").tail(4))
