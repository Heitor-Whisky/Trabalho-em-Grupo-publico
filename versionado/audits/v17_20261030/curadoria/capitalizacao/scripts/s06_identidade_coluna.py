"""What classe_pn_fora_do_conjunto is: identity against q_PN_total and the class columns over all rows; effect on me_documental; base rows per company."""
import sys, polars as pl
SP=sys.argv[1]
pl.Config.set_tbl_cols(30); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(36); pl.Config.set_tbl_width_chars(220)
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP)
pncols=["q_PN","q_PNA","q_PNB","q_PNC","q_PND"]; mecols=["me_ON","me_PN","me_PNA","me_PNB","me_PNC","me_PND"]
c=c.with_columns(pl.sum_horizontal([pl.col(x).fill_null(0) for x in pncols]).alias("soma_q_pn"),pl.sum_horizontal([pl.col(x).fill_null(0) for x in mecols]).alias("soma_me"))
c=c.with_columns((pl.col("q_PN_total")-pl.col("soma_q_pn")).alias("dif"),(pl.col("me_documental")/pl.col("soma_me")-1).alias("rme"))
nn=c.filter(pl.col("classe_pn_fora_do_conjunto").is_not_null())
print("linhas com a coluna",nn.height)
print("identidade q_PN_total - soma classes = coluna (rel<1e-6):",nn.filter(((pl.col("dif")/pl.col("classe_pn_fora_do_conjunto"))-1).abs()<1e-6).height)
print(nn.filter(((pl.col("dif")/pl.col("classe_pn_fora_do_conjunto"))-1).abs()>=1e-6).select("company_id","ano_mes","finalidade","q_PN_total","soma_q_pn","dif","classe_pn_fora_do_conjunto").head(20))
print("linhas sem a coluna mas com dif>0.5:",c.filter(pl.col("classe_pn_fora_do_conjunto").is_null()&(pl.col("dif").abs()>0.5)).height)
print(c.filter(pl.col("classe_pn_fora_do_conjunto").is_null()&(pl.col("dif").abs()>0.5)).group_by("company_id").len().sort("len",descending=True).head(20))
print("me_documental = soma me_ das classes, entre as linhas com a coluna (rel<1e-9):",nn.filter(pl.col("rme").abs()<1e-9).height, "de", nn.height)
print(nn.filter(pl.col("rme").abs()>=1e-9).group_by("company_id").agg(pl.len(),pl.col("rme").min().alias("mn"),pl.col("rme").max().alias("mx")))
# value of the omitted class at the most liquid price vs me_documental, monthly
m=nn.filter(pl.col("finalidade")=="mensal").with_columns((pl.col("classe_pn_fora_do_conjunto")*pl.col("preco_mais_liquida")).alias("me_omitido_ao_preco_liq"))
b=pl.read_parquet(BASE,columns=["company_id","ticker","name","formation_date","market_value","complete_mercado","share_class"]).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
j=m.join(b,on=["company_id","ano_mes"],how="inner")
print(j.group_by("company_id","ticker").agg(pl.col("name").first(),pl.len().alias("linhas_base"),pl.col("complete_mercado").sum().alias("mercado"),pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate"),
   (pl.col("me_omitido_ao_preco_liq")/pl.col("me_documental")).min().alias("rmin"),(pl.col("me_omitido_ao_preco_liq")/pl.col("me_documental")).max().alias("rmax"),
   ).sort("company_id"))
print(j.filter(pl.col("company_id").is_in(["BR_CVM_004170","BR_CVM_002437","BR_CVM_015458","BR_CVM_004863"])).select("company_id","ano_mes","ticker","q_ON","q_PN_total","classe_pn_fora_do_conjunto","p_ON","p_PN","p_PNA","p_PNB","preco_mais_liquida","me_documental","mktcap_serie_v2","market_value").sort("company_id","ano_mes"))
