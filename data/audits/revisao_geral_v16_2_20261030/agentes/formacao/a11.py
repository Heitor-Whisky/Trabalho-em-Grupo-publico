import polars as pl, json, os, re, sys
sys.path.insert(0, r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(40)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
RES=R+r"\audits\formacao_v16_2_20261030\resultado"
f=pl.read_parquet(T+r"\f.parquet")
s=f.filter(pl.col("provider_symbol").is_not_null())
# E: predecessor months used before succession date
su=pl.read_csv(R+r"\audits\formacao_v12_1_20261017\sucessoes_liquidez_v12_1.csv",infer_schema_length=0).with_columns(pl.col("succession_date").str.to_date())
e=s.join(su.select("provider_symbol","predecessor_symbol","succession_date"),on="provider_symbol")
print("E rows selected on successor before succession", e.filter(pl.col("formation_date")<pl.col("succession_date")).select("ticker","formation_date","succession_date","beta_months","beta_months_predecessor","beta_capm","occurrence_start"))
# F coverage
m=pl.read_parquet(RES+r"\candidatos_liquidez.parquet")
print(m.columns)
x=m.filter(pl.col("formation_date")>=pl.date(2011,6,30))
g=x.filter((pl.col("presence")>=0.95)&(pl.col("coverage_fraction")<1.0)&pl.col("full_history"))
print("presence>=.95 cov<1",g.height, g["company_id"].n_unique(), g.select(pl.col("coverage_fraction").min(),pl.col("coverage_fraction").median().alias("med")))
g2=x.filter((pl.col("presence")>=0.90)&(pl.col("coverage_fraction")<1.0))
print("presence>=.90 cov<1",g2.height)
sel=s.select("company_id","formation_date").with_columns(pl.lit(True).alias("selrow"))
g3=g.join(sel,on=["company_id","formation_date"],how="left")
print("  of which company unselected", g3.filter(pl.col("selrow").is_null()).height, g3.filter(pl.col("selrow").is_null())["company_id"].n_unique())
print(g3.filter(pl.col("selrow").is_null()).select("ticker","formation_date","presence","coverage_fraction","expected_sessions","covered_sessions","traded_sessions","mean_daily_volume").sort("mean_daily_volume",descending=True).head(15))
# G equity
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
names=pl.scan_parquet(F).collect_schema().names()
print([c for c in names if "equity" in c or "minorit" in c or "controll" in c or "parent" in c or "patrim" in c or "shares" in c][:40])
# I benchmark
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
b=pl.scan_parquet(B).select("formation_date","benchmark_available","excess_return_pct","excess_return_pct_winsor","split","signal_year","complete_mercado").collect()
print(b.group_by("benchmark_available").len()); print(b.filter(~pl.col("benchmark_available")).group_by("formation_date").len())
p=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("provider_symbol")=="^BVSP",pl.col("date").is_between(pl.date(2011,12,27),pl.date(2012,1,6))).select("date","adjusted_close","volume").collect(); print(p)
# RR Yahoo trade without B3 in lot padrao
vol=pl.scan_parquet(R+r"\audits\formacao_v16_20261028\volumes_liquidez_v16.parquet")
print(vol.collect_schema())
v=vol.select("provider_symbol","date","quantity","financial_volume").filter(pl.col("quantity")>0).collect()
print(v["provider_symbol"].n_unique())
yv=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("volume")>0).filter(pl.col("provider_symbol").is_in(s["provider_symbol"].unique().to_list())|pl.col("provider_symbol").is_in(pl.read_parquet(RES+r"\candidatos_liquidez.parquet")["provider_symbol"].unique().to_list())).select("provider_symbol","date","volume","close").collect()
n=yv.join(v.select("provider_symbol","date"),on=["provider_symbol","date"],how="anti")
print("yahoo vol>0 no b3",n.height,"of",yv.height)
top=n.with_columns(pl.col("date").dt.year().alias("y"),(pl.col("volume")*pl.col("close")).alias("fin")).group_by("provider_symbol").agg(pl.len().alias("n"),pl.col("y").min().alias("y0"),pl.col("y").max().alias("y1"),pl.col("fin").median().alias("medfin")).sort("n",descending=True).head(30)
print(top)
