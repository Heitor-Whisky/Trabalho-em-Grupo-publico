"""Five companies with classe_pn_fora_do_conjunto: what the column is, numerically."""
import polars as pl
pl.Config.set_tbl_cols(40); pl.Config.set_tbl_rows(60); pl.Config.set_fmt_str_lengths(30); pl.Config.set_tbl_width_chars(280)
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP)
b=pl.read_parquet(BASE,columns=["company_id","ticker","formation_date","market_value","complete_mercado","name","share_class"]).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
ids=c.filter(pl.col("classe_pn_fora_do_conjunto").is_not_null())["company_id"].unique().sort().to_list()
for cid in ids:
    print("=====",cid)
    bb=b.filter(pl.col("company_id")==cid)
    print(bb.group_by("ticker","name").agg(pl.len(),pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate"),pl.col("complete_mercado").sum().alias("mercado")))
    m=c.filter((pl.col("company_id")==cid)&(pl.col("finalidade")=="mensal")).sort("ano_mes")
    m=m.join(bb.select("ano_mes",pl.col("market_value").alias("base_mv"),"ticker"),on="ano_mes",how="left")
    sel=m.select("ano_mes","d","q_ON","q_PN","q_PNA","q_PNB","q_PNC","q_PND","q_PN_total","classe_pn_fora_do_conjunto","p_ON","p_PN","p_PNA","p_PNB","preco_mais_liquida","me_ON","me_PN","me_PNA","me_PNB","me_documental","mktcap_serie_v2","base_mv","doc_ON","doc_PN","tipo_doc_ON","estado_ON","estado_PN","estimada_PN","estimada_PNA","estimada_PNB","estimada_PNC")
    # sample around where the column is non-null
    nn=sel.filter(pl.col("classe_pn_fora_do_conjunto").is_not_null())
    print(nn.head(4)); print(nn.tail(4))
    # consecutive transition points
    print(nn.select("ano_mes","classe_pn_fora_do_conjunto","q_ON","q_PN_total","me_ON","me_documental","mktcap_serie_v2").unique("classe_pn_fora_do_conjunto",keep="first").sort("ano_mes"))
