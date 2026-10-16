import pandas as pd, numpy as np, os, polars as pl
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',300); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
nov=['BR_CVM_025011','BR_CVM_025640','BR_CVM_026620']
c=(pl.scan_parquet('data/audits/v11_20261004/basic_candidate_accounts_v11.parquet')
   .filter(pl.col('company_id').is_in(nov)&pl.col('account_code').is_in(['1','3.01'])&pl.col('consolidated'))
   .select(['company_id','reference_date','filing_version','account_code','exercise_order','start_date','end_date','analytic_value']).collect().to_pandas())
c['v']=(c.analytic_value.astype(float)/1e6).round(0)
c=c.sort_values('filing_version').groupby(['company_id','reference_date','account_code','exercise_order','start_date','end_date'],dropna=False).last().reset_index()
for cid in nov:
    g=c[c.company_id==cid]
    piv=[]
    for ref,h in g.groupby('reference_date'):
        a=h[(h.account_code=='1')&(h.end_date==ref)].v
        cur=h[(h.account_code=='3.01')&(h.exercise_order=='ÚLTIMO')&(h.start_date==ref[:4]+'-01-01')].v
        comp=h[(h.account_code=='3.01')&(h.exercise_order=='PENÚLTIMO')&(h.start_date.fillna('').str[5:]=='01-01')].v
        piv.append((ref,a.iloc[0] if len(a) else None,cur.iloc[0] if len(cur) else None,comp.iloc[0] if len(comp) else None,h.filing_version.max()))
    print(cid); print(pd.DataFrame(piv,columns=['ref','ativo','rec_ytd','rec_comp','ver']).to_string(index=False))
