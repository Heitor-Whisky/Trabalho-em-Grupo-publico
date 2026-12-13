import sys
from pathlib import Path
import pandas as pd, numpy as np
ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
d = pd.read_parquet(HERE/"ponte_linhas.parquet")
pc = ["company_id","reference_date","document_type","cfo_quarter","cfo_ttm","cfo_ytd_same_doc","cfo_ytd_same_doc_prior_year","cfo_ttm__route_class","observation_document"] 
p = pd.read_parquet(ROOT/"data/exports/v16_2_20261030/painel_fundamentos.parquet", columns=[c for c in pc if c!="observation_document"])
p["_ref"]=pd.to_datetime(p.reference_date)
idx=p.set_index(["company_id","_ref"])
def look(cid,ref,col):
    try:
        v=idx.loc[(cid,ref),col]
        return v.iloc[-1] if isinstance(v,pd.Series) else v
    except KeyError: return np.nan
x=d[d.dif_media.abs()>.03].copy()
x["ref12"]=x._ref-pd.DateOffset(years=1)+pd.offsets.MonthEnd(0)
x["ytd_orig"]=[look(c,r,"cfo_ytd_same_doc") for c,r in zip(x.company_id,x.ref12)]
x["dec_y"]=pd.to_datetime(x._ref.dt.year.astype(str)+"-12-31")
x["dec_y1"]=pd.to_datetime((x._ref.dt.year-1).astype(str)+"-12-31")
x["fy_comp_next"]=[look(c,r,"cfo_ytd_same_doc_prior_year") for c,r in zip(x.company_id,x.dec_y)]
x["fy"]=[look(c,r,"cfo_ytd_same_doc") for c,r in zip(x.company_id,x.dec_y)]
x["ttm_id"]=x.cfo_ytd_same_doc+x.cfo_exercicio_anterior-x.ytd_orig
x["res_id"]=(x.cfo_ttm-x.ttm_id)/x.assets_average
x["rev_comp"]=(x.cfo_ytd_same_doc_prior_year-x.ytd_orig)/x.assets_average
x["rev_fy"]=(x.fy_comp_next-x.cfo_exercicio_anterior)/x.assets_average
x.to_parquet(HERE/"ponte_operandos.parquet")
y=x[x.dif_media.abs()>.05].sort_values(["company_id","_ref"])
pd.set_option('display.width',200,'display.max_columns',30,'display.max_rows',100,'display.max_colwidth',14)
o=pd.DataFrame(dict(t=y.ticker,ref=y.reference_date.astype(str).str[:7],dif=y.dif_media*100,ytdc=y.cfo_ytd_same_doc_prior_year/1e6,orig=y.ytd_orig/1e6,fy=y.cfo_exercicio_anterior/1e6,fyn=y.fy_comp_next/1e6,res=y.res_id*100,revc=y.rev_comp*100,revf=y.rev_fy*100,route=y.cfo_ttm__route_class))
print(o.to_string(float_format=lambda v:f"{v:,.1f}",index=False))
print(y.cfo_ttm__route_class.value_counts().to_string())
