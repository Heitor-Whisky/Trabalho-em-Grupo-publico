import json,sys
import pandas as pd,numpy as np,pyarrow.parquet as pq
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',100)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
d=pd.read_parquet(B+r"\dicionario.parquet")
for v in ['v12_controladores','ln_me','ln_assets','bm','mom_pct','restituicao_capital_na_janela','capitalizacao_restrita','return_cross_check']:
    r=d[d.variable==v]; print(v,'=>',r[['definition','formula','limitation']].to_dict('records'))
# audit columns
sch=pq.read_schema(B+r"\observacoes_auditadas.parquet").names
print(len(sch))
print([c for c in sch if any(k in c.lower() for k in('equity','controlad','minorit','attrib','nci'))])
cols=['company_id','formation_date','reference_date','observation_document','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_ttm','net_income_total_ttm','cfo_ttm','roa_pct','cfo_assets_pct','asset_turnover','revenue_growth_pct','assets_average','same_statement_as_previous_date']
a=pd.read_parquet(B+r"\observacoes_auditadas.parquet",columns=[c for c in cols if c in sch]+['included_main','primary_exclusion'])
ir=[('BR_CVM_011975','2020-06-30'),('BR_CVM_014664','2019-03-31'),('BR_CVM_016101','2018-03-31'),('BR_CVM_023485','2018-03-31'),('BR_CVM_023507','2016-03-31'),('BR_CVM_025496','2022-06-30')]
a['fd']=pd.to_datetime(a.formation_date)
for c,dt in ir:
    t=pd.Timestamp(dt)
    x=a[(a.company_id==c)&(a.fd.between(t-pd.DateOffset(months=13),t+pd.DateOffset(months=7)))].sort_values('fd')
    print(x[['company_id','formation_date','reference_date','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_ttm','net_income_total_ttm','cfo_ttm','roa_pct','cfo_assets_pct','asset_turnover','revenue_growth_pct','included_main']].to_string())
# bounds
l=pd.read_parquet(B+r"\limites_winsorizacao.parquet")
print(l.groupby('variable').agg(nmin=('n','min'),nmed=('n','median'),chg=('changed','sum'),pop=('population','first')).to_string())
print(l[l.n<60].groupby('variable').size())
print(l[l.signal_date<'2012-07-01'].query("variable in ['roa_pct','return_future_pct','bm','mom_pct']")[['variable','signal_date','lower','upper','n','n_sample','changed']].to_string())
# n vs n_sample
x=l[l.population=='formation_eligible'].copy();x['r']=x.n/x.n_sample
print(x.groupby('variable').r.describe()[['min','50%','max']])
#2-digit
