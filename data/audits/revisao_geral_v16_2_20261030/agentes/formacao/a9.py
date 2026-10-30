import polars as pl, json, os
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(36)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
cfg=json.load(open(R+r"\audits\formacao_v16_2_20261030\formacao_v16_2.json"))
base=R+r"\audits\formacao_v16_2_20261030"
paths=[os.path.normpath(os.path.join(base,p)) for p in cfg["inputs"]["signal_reference_series"]]
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
syms=[s.replace(".SA",".B3") for s in f["provider_symbol"].unique().to_list() if s.endswith(".SA")]
br=[]
for p in paths:
    lf=pl.scan_parquet(p)
    br.append(lf.filter(pl.col("provider_symbol").is_in(syms)).sort("provider_symbol","date").with_columns(pl.col("date").shift(1).over("provider_symbol").alias("prev_date"),pl.col("close").shift(1).over("provider_symbol").alias("prev_close")).filter(pl.col("break_reason").is_not_null()).select("provider_symbol","date","prev_date","close","prev_close","break_reason","events","ex_marks").collect())
br=pl.concat(br); print(br.height); print(br.group_by("break_reason").len())
br=br.with_columns(pl.col("provider_symbol").str.replace(r"\.B3$",".SA").alias("y"))
yp=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("provider_symbol").is_in(br["y"].unique().to_list())).select(pl.col("provider_symbol").alias("y"),"date","adjusted_close","close").collect()
yp.write_parquet(T+r"\yp.parquet")
j=br.join(yp.rename({"date":"date","adjusted_close":"a1","close":"c1"}),on=["y","date"]).join(yp.rename({"date":"prev_date","adjusted_close":"a0","close":"c0"}),on=["y","prev_date"])
j=j.with_columns((pl.col("a1")/pl.col("a0")).log().alias("ly"),(pl.col("close")/pl.col("prev_close")).log().alias("lraw"))
print(j.height)
print(j.group_by("break_reason").agg(pl.len(),pl.col("ly").abs().median().alias("med_abs_ly"),(pl.col("ly").abs()>0.1).sum().alias("gt10"),(pl.col("ly").abs()>0.2).sum().alias("gt20"),pl.col("lraw").abs().median().alias("med_raw")))
big=j.filter(pl.col("ly").abs()>0.12).sort(pl.col("ly").abs(),descending=True)
print(big.select("y","date","break_reason","events","ex_marks","ly","lraw").head(50))
# in which rows mom-span covers such a bar, with adjust null, and not corrected
c=pl.read_csv(R+r"\audits\formacao_v16_2_20261030\resultado\correcoes_retorno.csv",infer_schema_length=0).select("provider_symbol",pl.col("entry_3m").str.to_date().alias("we"),pl.col("exit_3m").str.to_date().alias("wx"),"return_correction_type_3m")
b2=big.join(c.rename({"provider_symbol":"y"}),on="y",how="left").with_columns(((pl.col("date")>=pl.col("we"))&(pl.col("date")<=pl.col("wx"))).fill_null(False).alias("inw")).group_by("y","date","ly").agg(pl.col("inw").any(),pl.col("return_correction_type_3m").filter(pl.col("inw")).first().alias("t"))
print("big bars not in a corrected window", b2.filter(~pl.col("inw")).sort(pl.col("ly").abs(),descending=True))
s=f.filter(pl.col("mom_12_1").is_not_null()).join(b2.filter(~pl.col("inw")).rename({"y":"provider_symbol","date":"bd"}),on="provider_symbol").filter((pl.col("bd")>pl.col("mom_start_date"))&(pl.col("bd")<=pl.col("mom_end_date")))
print("rows mom affected",s.height,s["company_id"].n_unique()); print(s.select("ticker","formation_date","bd","ly","mom_12_1","mom_adjustment").head(30))
