import polars as pl, json, os, re, sys, datetime as dt
sys.dont_write_bytecode=True
sys.path.insert(0, r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
from marketdata.services import market_signals as ms
pl.Config.set_tbl_rows(45); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(36)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
RES=R+r"\audits\formacao_v16_2_20261030\resultado"
f=pl.read_parquet(T+r"\f.parquet")
# selection in the gap
for c,t in [("BR_CVM_024929","TIM"),("BR_CVM_025640","AESB"),("BR_CVM_026441","SRNA"),("BR_CVM_026620","AURE"),("BR_CVM_024252","SMLS")]:
    print(t,pl.scan_parquet(RES+r"\painel_formacao.parquet").filter(pl.col("company_id")==c).select("formation_date","selection_reason","ticker","candidate_ticker","candidate_count").collect().sort("formation_date").head(5).rows())
# Z last windows
s=f.filter(pl.col("provider_symbol").is_not_null())
z=s.filter(pl.col("return_status_3m")=="adjusted_close_missing_at_endpoint")
syms=z["provider_symbol"].unique().to_list()
yp=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("provider_symbol").is_in(syms)&pl.col("adjusted_close").is_not_null()).select("provider_symbol","date","adjusted_close","volume").collect()
sp=pl.scan_parquet(R+r"\audits\formacao_v16_20261028\series_b3_formacao_v16.parquet").filter(pl.col("provider_symbol").is_in(syms)).select("provider_symbol","date","adjusted_close",pl.col("volume").cast(pl.Int64),pl.col("adjustment_segment")).collect()
px=pl.concat([yp.with_columns(pl.lit(0,pl.Int64).alias("adjustment_segment")),sp])
px=px.filter(pl.col("volume")>0)
last=px.group_by("provider_symbol").agg(pl.col("date").max().alias("last"),pl.col("adjusted_close").sort_by("date").last().alias("plast"))
z2=z.join(last,on="provider_symbol",how="left").sort("last").select("ticker","provider_symbol","formation_date","entry_3m","exit_3m","last")
zz=z2.join(px.rename({"date":"entry_3m","adjusted_close":"pe"}).select("provider_symbol","entry_3m","pe"),on=["provider_symbol","entry_3m"],how="left").join(last,on="provider_symbol",how="left",suffix="_")
zz=zz.with_columns((pl.col("plast")/pl.col("pe")-1).alias("partial"),(pl.col("last")>pl.col("entry_3m")).alias("in_window"),(pl.col("exit_3m")-pl.col("last")).dt.total_days().alias("days_before_exit"))
print(zz.height, zz.select(pl.col("in_window").sum(),pl.col("partial").is_not_null().sum().alias("n_partial"),pl.col("partial").mean().alias("mean"),pl.col("partial").median().alias("med"),(pl.col("partial")<-0.3).sum().alias("lt-30"),(pl.col("partial")<-0.5).sum().alias("lt-50")))
print(zz.sort("partial").select("ticker","formation_date","entry_3m","exit_3m","last","partial","days_before_exit"))
# Q class switch: thin own history before selection
sc=s.sort("company_id","formation_date").with_columns(pl.col("provider_symbol").shift(1).over("company_id").alias("ps"))
sc=sc.with_columns(pl.col("occurrence_start").str.to_date(strict=False).alias("occ"))
# rows beta null with any earlier different selected symbol
hist=s.select("company_id",pl.col("provider_symbol").alias("oldsym"),pl.col("formation_date").alias("oldfd"))
bn=s.filter(pl.col("beta_capm").is_null()).join(hist,on="company_id").filter((pl.col("oldfd")<pl.col("formation_date"))&(pl.col("oldsym")!=pl.col("provider_symbol")))
bn=bn.group_by("company_id","formation_date").agg(pl.col("ticker").first(),pl.col("beta_months").first(),pl.col("beta_months_previous_selection").first(),pl.col("oldsym").unique(),pl.col("occurrence_start").first())
print("beta null with earlier other-symbol selection",bn.height, bn["company_id"].n_unique()); print(bn.sort("beta_months",descending=True).head(25))
print("sem_beta total",s.filter(pl.col("beta_capm").is_null()).height)
