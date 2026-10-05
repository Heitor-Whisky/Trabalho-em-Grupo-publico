import pandas as pd, numpy as np
cols=['company_id','reference_date','knowledge_date','observation_document','document_type','assets','assets_prior_year_at_current_cutoff','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_ytd_yoy_same_doc','revenue_quarter','net_income_total_ttm','source_consolidated']
P=pd.read_parquet('data/exports/v10g_20261003/painel_fundamentos.parquet',columns=cols)
P['reference_date']=pd.to_datetime(P.reference_date)
ev={'BR_CVM_022357':['2019-08-01','2023-01-06'],'BR_CVM_022349':['2024-08-01'],'BR_CVM_025291':['2024-08-01'],'BR_CVM_020788':['2022-04-01','2025-09-22'],'BR_CVM_019739':['2022-07-01'],'BR_CVM_021881':['2023-04-28'],'BR_CVM_024392':['2022-02-11'],'BR_CVM_013986':['2019-01-14'],'BR_CVM_021237':['2022-03-11'],'BR_CVM_017973':['2014-07-03'],'BR_CVM_020990':['2021-06-30','2022-01-21'],'BR_CVM_008087':['2021-06-30'],'BR_CVM_008672':['2021-11-19'],'BR_CVM_022187':['2022-06-30','2023-01-06']}
pd.set_option('display.width',250)
for c,ds in ev.items():
  p=P[P.company_id==c].sort_values('reference_date').copy()
  p['dln']=np.log(p.assets).diff().round(3)
  p['A_bi']=(p.assets/1e9).round(2)
  p['rev_ytd']=(p.revenue_ytd_same_doc/1e6).round(0); p['rev_ytd_py']=(p.revenue_ytd_same_doc_prior_year/1e6).round(0)
  for d in ds:
    d=pd.Timestamp(d)
    w=p[(p.reference_date>=d-pd.DateOffset(months=9))&(p.reference_date<=d+pd.DateOffset(months=27))]
    print('==',c,d.date())
    print(w[['reference_date','knowledge_date','document_type','A_bi','dln','rev_ytd','rev_ytd_py','revenue_ytd_yoy_same_doc','source_consolidated']].to_string(index=False))
