import polars as pl, json, sys, re
pl.Config.set_tbl_rows(70); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(34)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
A=R+r"\audits"
f=pl.read_parquet(T+r"\f.parquet")
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
cfg=json.load(open(R+r"\exports\mestrado_didatico_v16_2_20261030\config_used.json",encoding="utf8"))
print("maturity_predecessors",cfg.get("maturity_predecessors"))
b=pl.scan_parquet(B).select("company_id","formation_date","split","complete_mercado","complete_ampliado","complete_basico","beta_capm","mom_pct","bm","ln_me","beta_months","return_future_pct","capitalizacao_pos_documento","capitalizacao_restrita","capitalizacao_corrigida","sinal_mercado_ajustado").collect()
print(b.height, b.select(pl.col("complete_mercado").sum(),pl.col("complete_ampliado").sum(),pl.col("beta_capm").is_null().sum(),pl.col("mom_pct").is_null().sum(),pl.col("bm").is_null().sum(),pl.col("ln_me").is_null().sum()))
print(b.group_by("capitalizacao_pos_documento").len())
print(b["formation_date"].min(), b["formation_date"].max(), b.group_by("split").len())
pairs={"BR_CVM_024929":("TIMS3","BR_CVM_017639",),"BR_CVM_025640":("AESB3","BR_CVM_018970"),"BR_CVM_026441":("SRNA3","BR_CVM_023426"),"BR_CVM_026620":("AURE3","BR_CVM_002577"),"BR_CVM_024252":("SMLS3","BR_CVM_023140"),"BR_CVM_026000":("LAND3","BR_CVM_020354")}
for k,(t,p) in pairs.items():
    x=f.filter(pl.col("company_id")==k,pl.col("provider_symbol").is_not_null()).sort("formation_date")
    y=b.filter(pl.col("company_id")==k)
    prev=f.filter(pl.col("company_id")==p,pl.col("provider_symbol").is_not_null())
    print(t,"rows sel",x.height,"first",x["formation_date"].min(),"betanull",x.filter(pl.col("beta_capm").is_null()).height,"momnull",x.filter(pl.col("mom_12_1").is_null()).height,"| base rows",y.height,"beta null in base",y.filter(pl.col("beta_capm").is_null()).height,"mom null",y.filter(pl.col("mom_pct").is_null()).height,"| pred selected rows",prev.height,prev["formation_date"].max(),prev["provider_symbol"].unique().to_list())
# H1 rets None with previous
print("beta_months 0/null selected:",f.filter(pl.col("provider_symbol").is_not_null()).group_by(pl.col("beta_months").fill_null(-1).clip(-1,1)).len())
x=f.filter(pl.col("provider_symbol").is_not_null()&pl.col("beta_months").is_null())
print(x.select("ticker","formation_date").head())
print("previous null",f.filter(pl.col("provider_symbol").is_not_null()&pl.col("beta_months_previous_selection").is_null()).height)
print(f.filter(pl.col("provider_symbol").is_not_null()&pl.col("beta_months_previous_selection").is_null()).select("ticker","formation_date","occurrence_start","beta_months","return_status_3m").head(20))
# beta months dist
s=f.filter(pl.col("provider_symbol").is_not_null())
print(s.select(pl.col("beta_months_previous_selection").gt(0).sum().alias("prevrows"),pl.col("beta_months_predecessor").gt(0).sum().alias("predrows")))
# class switches
s2=s.sort("company_id","formation_date").with_columns(pl.col("provider_symbol").shift(1).over("company_id").alias("ps"),pl.col("formation_date").shift(1).over("company_id").alias("pf"),pl.col("share_class").shift(1).over("company_id").alias("pc"))
sw=s2.filter(pl.col("ps").is_not_null()&(pl.col("ps")!=pl.col("provider_symbol")))
print("switches",sw.height,"companies",sw["company_id"].n_unique())
print(sw.group_by("company_id").agg(pl.len(),pl.col("ticker").last()).sort("len",descending=True).head(15))
# switch-back flip flops within 4 quarters
ss=s2.with_columns(pl.col("provider_symbol").shift(2).over("company_id").alias("pps"))
print("flip A-B-A", ss.filter((pl.col("pps")==pl.col("provider_symbol"))&(pl.col("ps")!=pl.col("provider_symbol"))).height)
print("sw return next",sw.select(pl.col("return_status_3m").value_counts()).head())
print("gap in selection", s2.filter(pl.col("pf").is_not_null()).with_columns((pl.col("formation_date")-pl.col("pf")).dt.total_days().alias("g")).filter(pl.col("g")>100).height)
