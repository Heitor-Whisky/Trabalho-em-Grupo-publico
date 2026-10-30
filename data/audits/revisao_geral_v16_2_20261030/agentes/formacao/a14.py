import polars as pl, json, os, re, sys
sys.dont_write_bytecode=True
sys.path.insert(0, r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
from marketdata.services import market_signals as ms
pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(50)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
mcols=["company_id","formation_date","ticker","provider_symbol","occurrence_start","entry_3m","exit_3m","return_yahoo_adj_3m","return_original_3m","return_correction_type_3m","return_correction_evidence_3m","mom_12_1","mom_start_date","mom_end_date","mom_adjustment","return_status_3m"]
m=pl.scan_parquet(F).select(mcols).collect().filter(pl.col("provider_symbol").is_not_null())
cw=m.filter(pl.col("return_correction_type_3m").is_not_null())
print(cw.group_by("return_correction_type_3m").agg(pl.len(),pl.col("provider_symbol").str.ends_with(".SA").sum().alias("yahoo")))
# C evidence
ev=cw.filter(pl.col("return_correction_type_3m")!="b3_series").select("ticker","formation_date","entry_3m","exit_3m","return_correction_evidence_3m")
rows=[]
for r in ev.iter_rows(named=True):
    t=r["return_correction_evidence_3m"] or ""
    br=[x.group(0) for x in ms.DATE_BR.finditer(t)]
    d=ms.event_dates(t,r["entry_3m"],r["exit_3m"])
    noyear=[x for x in br if x.count("/")==1]
    rows.append(dict(ticker=r["ticker"],fd=r["formation_date"],n=len(d),dates=str(d)[:60],noyear=str(noyear)[:40],ev=t[:140]))
e=pl.DataFrame(rows)
print(e.filter(pl.col("noyear")!="[]").head(40))
print("evid with no dates",e.filter(pl.col("n")==0).height,e.height)
# ratio-like tokens anywhere in evidence, e.g. 10/1, 1/10
ratio=[r for r in rows if re.search(r"\b\d{1,2}/\d{1,2}\b(?!/)",r["ev"])]
print(len(ratio))
