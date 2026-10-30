import polars as pl, json
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(220); pl.Config.set_fmt_str_lengths(26)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
b=pl.scan_parquet(B).select("company_id","formation_date","ticker","market_value","ln_me","bm","bm_winsor","equity_total","complete_mercado","capitalizacao_restrita","capitalizacao_corrigida","capitalizacao_quantidade_documental","benchmark_available","excess_return_pct","formacao_2011","return_future_pct").collect().with_columns(pl.col("formation_date").cast(pl.Date))
print(b.group_by("formation_date").agg(pl.len(),pl.col("benchmark_available").sum().alias("ok"),pl.col("complete_mercado").sum().alias("cm")).sort("formation_date").head(5))
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","mktcap_serie_v2").collect()
x=b.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(cap,on=["company_id","ano_mes"],how="left")
t=[("MMXM3","2012-09-30"),("RDNI3","2016-12-31"),("TCNO4","2019-06-30"),("PRIO3","2023-03-31"),("DOTZ3","2023-03-31"),("GMAT3","2023-09-30"),("JFEN3","2018-03-31"),("NEXP3","2022-06-30"),("HETA4","2021-06-30"),("EMAE4","2025-09-30")]
for k,d in t:
    r=x.filter((pl.col("ticker")==k)&(pl.col("formation_date")==pl.lit(d).str.to_date()))
    print(k,d,r.select("market_value","mktcap_serie_v2","bm","bm_winsor","complete_mercado","capitalizacao_restrita","capitalizacao_quantidade_documental").rows())
e=x.filter(pl.col("ticker").str.starts_with("EALT")).sort("formation_date").select("ticker","formation_date","market_value","mktcap_serie_v2","bm","complete_mercado","capitalizacao_restrita")
print(e.filter(pl.col("formation_date").is_between(pl.date(2018,6,30),pl.date(2020,9,30))))
