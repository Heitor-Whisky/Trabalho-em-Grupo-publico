import polars as pl, json, os
pl.Config.set_tbl_rows(70); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(26)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
cfg=json.load(open(R+r"\audits\formacao_v16_2_20261030\formacao_v16_2.json"))
base=R+r"\audits\formacao_v16_2_20261030"
paths=[os.path.normpath(os.path.join(base,p)) for p in cfg["inputs"]["signal_reference_series"]]
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
b=pl.scan_parquet(B).select("company_id","formation_date","return_cross_check","janela_com_alerta","marca_x_sem_fator_na_janela","situacao_especial_na_janela","subscricao_banda_maior_1pp","restituicao_capital_na_janela","return_extreme_review","return_future_pct").collect().with_columns(pl.col("formation_date").cast(pl.Date))
print(b.group_by("return_cross_check").len())
yp=pl.read_parquet(T+r"\yp.parquet")
syms=[s.replace(".SA",".B3") for s in f["provider_symbol"].unique().to_list() if s.endswith(".SA")]
br=[]
for p in paths:
    lf=pl.scan_parquet(p)
    br.append(lf.filter(pl.col("provider_symbol").is_in(syms)).sort("provider_symbol","date").with_columns(pl.col("date").shift(1).over("provider_symbol").alias("prev_date"),pl.col("close").shift(1).over("provider_symbol").alias("prev_close")).filter(pl.col("break_reason").is_not_null()).select("provider_symbol","date","prev_date","close","prev_close","break_reason","events","ex_marks","cash_per_share","share_ratio").collect())
br=pl.concat(br).with_columns(pl.col("provider_symbol").str.replace(r"\.B3$",".SA").alias("provider_symbol"))
j=br.join(yp.rename({"y":"provider_symbol","adjusted_close":"a1","close":"c1"}),on=["provider_symbol","date"]).join(yp.rename({"y":"provider_symbol","date":"prev_date","adjusted_close":"a0","close":"c0"}),on=["provider_symbol","prev_date"])
j=j.with_columns((pl.col("a1")/pl.col("a0")).log().alias("ly"),(pl.col("close")/pl.col("prev_close")).log().alias("lraw"),(pl.col("c1")/pl.col("c0")).log().alias("lyc"))
# windows containing the bar
w=f.select("company_id","ticker","provider_symbol","formation_date","entry_3m","exit_3m","return_yahoo_adj_3m","return_status_3m","return_correction_type_3m")
h=j.join(w,on="provider_symbol").filter((pl.col("date")>pl.col("entry_3m"))&(pl.col("date")<=pl.col("exit_3m")))
print("break bars in selected windows",h.height, h.group_by("return_status_3m").len(), h.group_by("return_correction_type_3m").len())
u=h.filter(pl.col("return_correction_type_3m").is_null()&(pl.col("return_status_3m")=="observed")).join(b,on=["company_id","formation_date"],how="left")
print("uncorrected observed",u.height,"in base",u.filter(pl.col("return_future_pct").is_not_null()).height)
print(u.group_by("break_reason").agg(pl.len(),(pl.col("ly").abs()>0.1).sum().alias("gt10")))
print(u.filter(pl.col("ly").abs()>0.1).sort(pl.col("ly").abs(),descending=True).select("ticker","formation_date","date","break_reason","events","ex_marks","ly","lraw","return_yahoo_adj_3m","return_cross_check","janela_com_alerta","return_extreme_review").head(60))
