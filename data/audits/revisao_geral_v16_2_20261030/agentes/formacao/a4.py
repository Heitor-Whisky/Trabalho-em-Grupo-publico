import polars as pl, json, sys, re
pl.Config.set_tbl_rows(70); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(34)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
A=R+r"\audits"
c=pl.read_csv(A+r"\formacao_v16_20261028\candidatos_v16.csv",infer_schema_length=0).with_columns(pl.col("valid_from").str.to_date(),pl.col("valid_to").str.to_date(strict=False))
print(c.columns, c.height, c["valid_to"].max())
print("symbols in >1 company", c.group_by("provider_symbol").agg(pl.col("company_id").n_unique().alias("n"),pl.col("ticker").first(),pl.col("issuer_name").unique().alias("iss")).filter(pl.col("n")>1))
# adjacency between issuers
e=c.filter(pl.col("valid_to").is_not_null()).select(pl.col("company_id").alias("a"),pl.col("ticker").alias("ta"),pl.col("valid_to").alias("end"),pl.col("issuer_name").alias("na"))
s=c.select(pl.col("company_id").alias("b"),pl.col("ticker").alias("tb"),pl.col("valid_from").alias("start"),pl.col("issuer_name").alias("nb"),pl.col("left_censored").alias("lc"))
j=e.join(s,how="cross").filter((pl.col("a")!=pl.col("b"))&((pl.col("start")-pl.col("end")).dt.total_days().is_between(-30,30))&(pl.col("lc")!="true"))
print(j.height)
# same stem or same name fragments
j=j.with_columns((pl.col("ta").str.slice(0,4)==pl.col("tb").str.slice(0,4)).alias("stem"))
print(j.filter(pl.col("stem")))
print(j.filter(~pl.col("stem")).sort("end").select("a","ta","end","na","b","tb","start","nb").head(60))
print("=======")
k=j.filter(pl.col("end")>=pl.date(2012,1,1)).with_columns((pl.col("start")-pl.col("end")).dt.total_days().alias("gap"))
# restrict: B must have no earlier candidate
firstb=c.group_by("company_id").agg(pl.col("valid_from").min().alias("fb"))
lasta=c.group_by("company_id").agg(pl.col("valid_to").max().alias("la"),pl.col("valid_to").is_null().any().alias("open"))
k=k.join(firstb,left_on="b",right_on="company_id").filter(pl.col("start")==pl.col("fb")).join(lasta,left_on="a",right_on="company_id").filter(~pl.col("open")&(pl.col("end")==pl.col("la")))
print(k.height); print(k.sort("end").select("a","ta","end","na","b","tb","start","nb","gap"))
print("#######")
k2=k.filter(pl.col("gap").is_between(-3,6)).sort("end")
print(k2.select("ta","end","na","tb","start","nb","gap","a","b").to_pandas().to_string())
for x in ["BR_CVM_023264","BR_CVM_018112","BR_CVM_023574","BR_CVM_022438","BR_CVM_018970","BR_CVM_018350","BR_CVM_017450","BR_CVM_023450"]:
    print(x,c.filter(pl.col("company_id")==x).select("ticker","valid_from","valid_to","issuer_name").rows())
