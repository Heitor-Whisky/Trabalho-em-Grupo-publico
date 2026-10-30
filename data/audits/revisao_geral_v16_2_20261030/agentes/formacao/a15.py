import polars as pl, json, os, re, sys, datetime as dt
sys.dont_write_bytecode=True
sys.path.insert(0, r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
from marketdata.services import market_signals as ms
pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(40)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
mcols=["company_id","formation_date","ticker","provider_symbol","occurrence_start","entry_3m","exit_3m","return_yahoo_adj_3m","return_original_3m","return_correction_type_3m","return_correction_evidence_3m","mom_12_1","mom_start_date","mom_end_date","mom_adjustment","return_status_3m"]
m=pl.scan_parquet(F).select(mcols).collect().filter(pl.col("provider_symbol").is_not_null())
b3w=m.filter((pl.col("return_correction_type_3m")=="b3_series"))
syms=sorted(b3w["provider_symbol"].unique().to_list()); print(len(syms))
yp=pl.scan_parquet(R+r"\research\precos_yahoo_v12_20261017\precos.parquet").filter(pl.col("provider_symbol").is_in(syms)).select("provider_symbol","date","adjusted_close","close","volume").collect()
tr=pl.scan_parquet(R+r"\audits\formacao_v16_20261028\volumes_liquidez_v16.parquet").filter((pl.col("quantity")>0)&pl.col("provider_symbol").is_in(syms)).select("provider_symbol","date").collect()
ref=pl.read_parquet(T+r"\ref.parquet").filter(pl.col("provider_symbol").is_in([s.replace(".SA",".B3") for s in syms]))
mon=ms.monthly_prices(yp,set(syms),tr)
rm=ms.monthly_prices(ref,set(ref["provider_symbol"].unique().to_list()))
win=ms.correction_windows(m.filter(pl.col("provider_symbol").is_in(syms)),0.01,None)
print(win.group_by("w_type","w_material").len())
r=ms.corrected_returns(ms.monthly_returns(mon),rm,win,0.05)
# per window: months overlapped
mat=win.filter(pl.col("w_material")&(pl.col("w_type")=="b3_series"))
o=r.join(mat.select("provider_symbol","w_entry","w_exit","w_k","w_formation"),on="provider_symbol").filter((pl.col("w_entry")<pl.col("date"))&(pl.col("prev_date")<pl.col("w_exit")))
agg=o.group_by("provider_symbol","w_entry","w_exit","w_k","w_formation").agg(pl.len().alias("n"),pl.col("replaced").sum().alias("rep"),pl.col("excluded").sum().alias("exc"),(((1+pl.col("ret_used"))/(1+pl.col("ret"))).product()).alias("fac"))
print(agg.group_by("rep","exc").len().sort("rep","exc"))
mix=agg.filter((pl.col("rep")>0)&(pl.col("exc")>0)); print("mixed windows",mix.height); print(mix.sort("w_entry"))
# which mom rows affected: span contains a mixed window
hit=m.filter(pl.col("mom_12_1").is_not_null()).join(mix.select("provider_symbol","w_entry","w_exit","w_k","fac"),on="provider_symbol").filter((pl.col("w_entry")>pl.col("mom_start_date"))&(pl.col("w_exit")<=pl.col("mom_end_date")))
print("mom rows with mixed window inside",hit.height); print(hit.select("ticker","formation_date","mom_12_1","mom_adjustment","w_entry","w_exit","w_k","fac").head(20))
# also: replaced by divergence with month partly overlapping non-b3 etc
print(r.group_by("replaced","excluded").len())
