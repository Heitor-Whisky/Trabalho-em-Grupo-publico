import json,sys,os
sys.dont_write_bytecode=True
import pandas as pd,numpy as np
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',60)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
pc=['company_id','reference_date','net_income_total_ttm','net_income_total_ytd_same_doc','net_income_total_ytd_same_doc_prior_year','cfo_ttm','cfo_ytd_same_doc','cfo_ytd_same_doc_prior_year','revenue_ttm','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year']
p=pd.read_parquet(R+r"\data\exports\v16_2_20261030\painel_fundamentos.parquet",columns=pc)
p['ref']=pd.to_datetime(p.reference_date)
keep=['company_id','reference_date','formation_date','assets_average','complete_basico','complete_ampliado','complete_mercado','roa_pct','cfo_assets_pct','roa_pct_winsor','cfo_assets_pct_winsor','name','non_civil_accounting_end']
base=b[keep].copy()
base['ref']=pd.to_datetime(base.reference_date)
# exclude non-December fiscal years: rows of companies with a DFP month other than December are dropped by requiring FY value at 12/31
for v in ['net_income_total','cfo','revenue']:
    fy=p[p.ref.dt.month==12].assign(y=lambda x:x.ref.dt.year)[['company_id','y',v+'_ytd_same_doc']].rename(columns={v+'_ytd_same_doc':'fy'})
    q=p[p.ref.dt.month.isin([3,6,9])].assign(y=lambda x:x.ref.dt.year-1).merge(fy,on=['company_id','y'],how='left')
    q['implied']=q[v+'_ytd_same_doc']+q.fy-q[v+'_ytd_same_doc_prior_year']
    x=base.merge(q[['company_id','ref','implied',v+'_ttm']],on=['company_id','ref'],how='inner').dropna(subset=['implied',v+'_ttm'])
    x['gap_pp']=100*(x[v+'_ttm']-x.implied)/x.assets_average
    print(v,'rows',len(x),'|gap|>1pp',int((x.gap_pp.abs()>1).sum()),'>5pp',int((x.gap_pp.abs()>5).sum()),'>20pp',int((x.gap_pp.abs()>20).sum()),'firms>5pp',x[x.gap_pp.abs()>5].company_id.nunique(),'in mercado>5pp',int(((x.gap_pp.abs()>5)&x.complete_mercado).sum()))
    if v!='revenue':
        print(x.reindex(x.gap_pp.abs().sort_values(ascending=False).index).head(14)[['name','formation_date','reference_date',v+'_ttm','implied','gap_pp','roa_pct','roa_pct_winsor','cfo_assets_pct_winsor','complete_mercado']].to_string())
