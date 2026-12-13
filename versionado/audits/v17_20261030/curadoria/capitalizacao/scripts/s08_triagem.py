"""Triage: base rows with |ln(me/mktcap_serie_v2)| > ln 2, by company; and what excursao_quantidade flags on the base (same function as the gate).
Writes triagem_linhas.csv and excursoes.csv in the delivery folder. Imports marketdata read-only."""
import math, sys, polars as pl, pandas as pd
from marketdata.validation.research_gate import quantity_excursions
pl.Config.set_tbl_cols(30); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_width_chars(240)
D="data/audits/v17_20261030/curadoria/capitalizacao/"
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","mktcap_serie_v2","q_ON","q_PN_total","classe_pn_fora_do_conjunto","preco_mais_liquida","doc_ON","tipo_doc_ON","pub_ON","ref_ON","emitidas_ON","tes_ON","me_ON","me_PN","me_PNA","me_PNB","p_ON","p_PN")
bcols=["estimation_id","company_id","ticker","name","formation_date","market_value","bm","return_future_pct","complete_mercado","complete_ampliado","complete_basico","capitalizacao_unit","capitalizacao_unit_alupar","capitalizacao_direitos_economicos","capitalizacao_corrigida","capitalizacao_restrita","capitalizacao_quantidade_documental","capitalizacao_pos_documento","evento_societario","restituicao_capital_na_janela"]
b=pl.read_parquet(BASE,columns=bcols).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
j=b.join(c,on=["company_id","ano_mes"],how="left").with_columns((pl.col("market_value")/pl.col("mktcap_serie_v2")).alias("razao"))
j=j.with_columns(pl.col("razao").log().abs().alias("abslr"))
t=j.filter(pl.col("abslr")>math.log(2)).sort("ticker","ano_mes")
print("linhas >ln2:",t.height,"mercado:",t["complete_mercado"].sum(),"companhias:",t["company_id"].n_unique(), "base com referencia:",j.filter(pl.col("razao").is_not_null()).height)
g=t.group_by("company_id","ticker").agg(pl.len().alias("n"),pl.col("complete_mercado").sum().alias("merc"),pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate"),pl.col("razao").median().alias("med"),pl.col("razao").min().alias("min"),pl.col("razao").max().alias("max"),
  pl.col("capitalizacao_unit").any().alias("unit"),pl.col("capitalizacao_direitos_economicos").any().alias("dir"),pl.col("capitalizacao_corrigida").any().alias("corr"),pl.col("capitalizacao_quantidade_documental").any().alias("qdoc"),pl.col("capitalizacao_restrita").any().alias("restr")).sort("n",descending=True)
print(g)
t.select("estimation_id","company_id","ticker","ano_mes","market_value","mktcap_serie_v2","razao","complete_mercado","q_ON","q_PN_total","doc_ON","tipo_doc_ON","pub_ON").write_csv(D+"triagem_linhas.csv")
pdf=pl.read_parquet(BASE,columns=["estimation_id","company_id","formation_date","market_value","return_future_pct","evento_societario","restituicao_capital_na_janela"]).to_pandas()
e=quantity_excursions(pdf)
e=e.join(pl.read_parquet(BASE,columns=["company_id","ticker"]).unique("company_id"),on="company_id",how="left")
print("excursoes",e.height,"com_evento",e["com_evento"].sum(),"linhas",e["formations"].sum())
print(e.select("company_id","ticker","first_formation","last_formation","formations","factor","com_evento").sort("ticker"))
e.write_csv(D+"excursoes.csv")
