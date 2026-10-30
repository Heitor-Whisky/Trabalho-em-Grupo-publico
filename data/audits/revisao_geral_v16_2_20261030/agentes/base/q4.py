import json,sys
import pandas as pd,numpy as np,polars as pl,pyarrow.parquet as pq
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',140)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
doc=pd.read_parquet(R+r"\data\audits\v16_20261028\documents_v16.parquet",columns=['document_key','company_id','document_type','reference_date','economic_starts','economic_ends'])
ir=b[b.revenue_growth_period_irregular]
for r in ir.itertuples():
    x=doc[doc.document_key==r.revenue_growth_document].drop_duplicates('document_key')
    print(r.name,r.reference_date,r.revenue_growth_document)
    if len(x):
        print('  starts',sorted(str(v)[:10] for v in x.economic_starts.iloc[0]))
        print('  ends  ',sorted(str(v)[:10] for v in x.economic_ends.iloc[0]))
# how frequent are documents' "start = previous day of fiscal" patterns
print('turnover<0',int((b.asset_turnover<0).sum()),'revenue_ttm<0',int((b.revenue_ttm<0).sum()),'cfo admiss')
print(b[b.revenue_ttm<0][['name','formation_date','reference_date','revenue_ttm','revenue_ytd_same_doc','asset_turnover','asset_turnover_winsor','complete_opcional']].to_string())
# TTM vs quarterly bridge for revenue, using audit rows and FY values from the same company
cols=['company_id','formation_date','reference_date','revenue_ttm','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','included_main','net_income_total_ttm','cfo_ttm']
a=pd.read_parquet(B+r"\observacoes_auditadas.parquet",columns=cols)
a['ref']=pd.to_datetime(a.reference_date)
a=a.drop_duplicates(['company_id','reference_date'])
fy=a[a.ref.dt.month==12].assign(y=lambda x:x.ref.dt.year)[['company_id','y','revenue_ttm','revenue_ytd_same_doc']].rename(columns={'revenue_ytd_same_doc':'fy_ytd','revenue_ttm':'fy_ttm'})
q=a[a.ref.dt.month.isin([3,6,9])].assign(y=lambda x:x.ref.dt.year-1).merge(fy,on=['company_id','y'],how='left')
q['implied']=q.revenue_ytd_same_doc+q.fy_ytd-q.revenue_ytd_same_doc_prior_year
q['dif']=(q.revenue_ttm/q.implied-1)
ok=q.dropna(subset=['implied','revenue_ttm'])
print('n',len(ok),'|dif|>1%',int((ok.dif.abs()>.01).sum()),'>5%',int((ok.dif.abs()>.05).sum()),'>20%',int((ok.dif.abs()>.2).sum()),'in main >5%',int(((ok.dif.abs()>.05)&ok.included_main).sum()))
print(ok[ok.included_main&(ok.dif.abs()>.2)].sort_values('dif')[['company_id','reference_date','revenue_ttm','implied','dif']].head(25).to_string())
# panel columns for NI/CFO bridge
import glob
p=pq.read_schema(R+r"\data\exports\v16_2_20261030\painel_fundamentos.parquet").names
print(len(p),[c for c in p if ('net_income' in c or 'cfo' in c) and 'gap' not in c][:50])
