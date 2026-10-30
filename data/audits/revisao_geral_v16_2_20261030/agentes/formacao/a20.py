import polars as pl, json, os, re, sys, datetime as dt
sys.dont_write_bytecode=True
sys.path.insert(0, r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
from marketdata.services import market_signals as ms
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(200); pl.Config.set_fmt_str_lengths(26)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
b=pl.scan_parquet(B).select("company_id","formation_date","ticker","provider_symbol","occurrence_start","mom_pct","mom_adjustment","beta_capm","bm","ln_me","market_value","complete_mercado","complete_ampliado").collect().with_columns(pl.col("formation_date").cast(pl.Date))
b=b.with_columns(pl.col("provider_symbol").str.ends_with(".B3").alias("isb3"),pl.col("occurrence_start").cast(pl.String).str.slice(0,10).str.to_date(strict=False).alias("occ")).with_columns(((pl.col("formation_date")-pl.col("occ")).dt.total_days()>=400).alias("aged"))
print(b.filter(pl.col("aged")).group_by("isb3").agg(pl.len(),pl.col("mom_pct").is_null().sum().alias("n_null"),pl.col("mom_pct").is_null().mean().alias("mom_null"),pl.col("beta_capm").is_null().mean().alias("beta_null"),pl.col("complete_mercado").mean().alias("cm"),pl.col("complete_ampliado").mean().alias("ca")))
# formation-month pub>d
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","d","pub_ON","pub_PN","q_ON","q_PN","q_PNA","q_PNB","q_PNC","q_PND","mktcap_serie_v2","me_documental","ref_ON","tipo_doc_ON").collect()
x=f.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(cap,on=["company_id","ano_mes"],how="left")
print("pub>d at formation",x.filter((pl.col("pub_ON")>pl.col("d"))|(pl.col("pub_PN")>pl.col("d"))).select("ticker","formation_date","d","pub_ON","pub_PN"))
# multi-quarter excursions in Q: level L, moves |ln|>.5, comes back within 8 quarters to within 15%
qs=["q_ON","q_PN","q_PNA","q_PNB","q_PNC","q_PND"]
x=x.with_columns(pl.sum_horizontal([pl.col(c).fill_null(0) for c in qs]).alias("Q")).sort("company_id","formation_date")
rows=[]
for (cid,),g in x.select("company_id","ticker","formation_date","Q","market_value","mktcap_serie_v2").partition_by("company_id",as_dict=True,maintain_order=True).items():
    q=g["Q"].to_list(); d=g["formation_date"].to_list(); t=g["ticker"].to_list(); mv=g["market_value"].to_list(); sv=g["mktcap_serie_v2"].to_list()
    import math
    i=1
    while i<len(q):
        if q[i-1] and q[i] and abs(math.log(q[i]/q[i-1]))>0.5:
            for j in range(i+1,min(i+9,len(q))):
                if q[j] and abs(math.log(q[j]/q[i-1]))<0.15:
                    rows.append(dict(ticker=t[i],start=d[i],end=d[j-1],n=j-i,q0=q[i-1],q1=q[i],fac=q[i]/q[i-1],mv=mv[i],serie=sv[i]))
                    i=j;break
        i+=1
e=pl.DataFrame(rows); print(e.height,e["n"].sum()); print(e.sort("start"))
keys=[]
for r in rows:
    pass
# D sibling-class windows
m=pl.scan_parquet(F).select("company_id","formation_date","ticker","provider_symbol","entry_3m","exit_3m","return_correction_type_3m","return_yahoo_adj_3m","return_original_3m","mom_12_1","mom_start_date","mom_end_date","mom_adjustment").collect().filter(pl.col("provider_symbol").is_not_null())
w=ms.correction_windows(m,0.01,None).filter(pl.col("w_material")).join(m.select("provider_symbol","company_id").unique(),on="provider_symbol").select("company_id",pl.col("provider_symbol").alias("wsym"),"w_entry","w_exit","w_type")
h=m.filter(pl.col("mom_12_1").is_not_null()).join(w,on="company_id").filter((pl.col("wsym")!=pl.col("provider_symbol"))&(pl.col("w_exit")<=pl.col("formation_date"))&(pl.col("w_entry")<pl.col("mom_end_date"))&(pl.col("w_exit")>pl.col("mom_start_date")))
print("mom rows overlapping sibling corrected window",h.height,h.select(pl.struct("company_id","formation_date").n_unique()).item()); print(h.group_by("mom_adjustment").len()); print(h.sort("formation_date").select("ticker","formation_date","wsym","w_entry","w_exit","w_type","mom_12_1","mom_adjustment").head(14))
