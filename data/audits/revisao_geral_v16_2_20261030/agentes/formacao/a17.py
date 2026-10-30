import polars as pl, json, os, re, sys, datetime as dt
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(36)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
b=pl.scan_parquet(B).select("company_id","formation_date","ticker","provider_symbol","price_source","occurrence_start","mom_pct","mom_adjustment","beta_capm","bm","ln_me","market_value","market_value_date","complete_mercado","complete_ampliado","return_future_pct","capitalizacao_pos_documento","capitalizacao_restrita","capitalizacao_corrigida","capitalizacao_unit","capitalizacao_quantidade_documental","entry_date","exit_date").collect().with_columns(pl.col("formation_date").cast(pl.Date))
b=b.with_columns(pl.col("provider_symbol").str.ends_with(".B3").alias("isb3"),pl.col("occurrence_start").cast(pl.String).str.slice(0,10).str.to_date(strict=False).alias("occ")).with_columns(((pl.col("formation_date")-pl.col("occ")).dt.total_days()>=400).alias("aged"))
print(b.filter(pl.col("aged")).group_by("isb3").agg(pl.len(),pl.col("mom_pct").is_null().mean().alias("mom_null"),pl.col("beta_capm").is_null().mean().alias("beta_null"),pl.col("complete_mercado").mean().alias("cm"),pl.col("complete_ampliado").mean().alias("ca")))
print(b.filter(pl.col("mom_pct").is_null()&pl.col("aged")).group_by("isb3","mom_adjustment").len().sort("isb3","len"))
# ever-delisted firms (valid_to set) vs mom null
sp=pl.scan_parquet(R+r"\audits\formacao_v16_20261028\series_b3_formacao_v16.parquet").select("provider_symbol","date","adjustment_segment",pl.col("volume")).filter(pl.col("volume")>0).collect()
sp=sp.with_columns(pl.col("date").dt.truncate("1mo").alias("mo")).sort("provider_symbol","date").group_by("provider_symbol","mo",maintain_order=True).last()
x=b.filter(pl.col("isb3")&pl.col("mom_pct").is_null()&pl.col("aged")).with_columns(pl.col("formation_date").dt.offset_by("-1mo").dt.truncate("1mo").alias("m1"),pl.col("formation_date").dt.offset_by("-12mo").dt.truncate("1mo").alias("m12"))
x=x.join(sp.rename({"mo":"m1","adjustment_segment":"se","date":"de"}),on=["provider_symbol","m1"],how="left").join(sp.rename({"mo":"m12","adjustment_segment":"ss","date":"ds"}),on=["provider_symbol","m12"],how="left")
print("b3 mom null: both bars",x.filter(pl.col("se").is_not_null()&pl.col("ss").is_not_null()).height,"diff seg",x.filter(pl.col("se")!=pl.col("ss")).height, "missing bar",x.filter(pl.col("se").is_null()|pl.col("ss").is_null()).height, "total",x.height)
# ME continuity
s=b.filter(pl.col("market_value").is_not_null()).sort("company_id","formation_date").with_columns(pl.col("market_value").shift(1).over("company_id").alias("pm"),pl.col("formation_date").shift(1).over("company_id").alias("pf"),pl.col("return_future_pct").shift(1).over("company_id").alias("pr"))
s=s.filter(((pl.col("formation_date")-pl.col("pf")).dt.total_days()<=93)&pl.col("pr").is_not_null()).with_columns(((pl.col("market_value")/pl.col("pm")).log()-(1+pl.col("pr")/100).log()).alias("gap"))
print(s.height, s.select((pl.col("gap").abs()>0.7).sum().alias("gt2x"),(pl.col("gap").abs()>1.1).sum().alias("gt3x"),(pl.col("gap").abs()>1.6).sum().alias("gt5x")))
print(s.filter(pl.col("gap").abs()>0.9).sort(pl.col("gap").abs(),descending=True).select("ticker","formation_date","pm","market_value","pr","gap","capitalizacao_restrita","capitalizacao_corrigida","capitalizacao_unit").head(30))
c=pl.scan_parquet(R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet").filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","me_documental","mktcap_serie_v2","pub_ON","pub_PN","d").collect()
y=b.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(c,on=["company_id","ano_mes"],how="left")
print(y.select(((pl.col("me_documental")/pl.col("mktcap_serie_v2")).log().abs()>0.7).sum().alias("gt2x"),pl.col("mktcap_serie_v2").is_not_null().sum().alias("nn")))
print(y.filter(((pl.col("me_documental")/pl.col("mktcap_serie_v2")).log().abs()>0.7)).group_by("company_id").agg(pl.len(),pl.col("ticker").last(),(pl.col("me_documental")/pl.col("mktcap_serie_v2")).median().alias("ratio"),pl.col("formation_date").min().alias("d0"),pl.col("formation_date").max().alias("d1")).sort("len",descending=True).head(20))
print(y.filter(pl.col("capitalizacao_pos_documento")).select("ticker","formation_date","market_value_date","pub_ON","pub_PN","market_value","complete_mercado"))
