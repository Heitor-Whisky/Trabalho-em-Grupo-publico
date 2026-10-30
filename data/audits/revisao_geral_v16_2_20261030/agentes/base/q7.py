import json,sys,os
sys.dont_write_bytecode=True
import pandas as pd,numpy as np,pyarrow.parquet as pq
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',250,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',44)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
P=R+r"\data\exports\v16_2_20261030\painel_fundamentos.parquet"
sch=pq.read_schema(P).names
pc=['company_id','reference_date','cfo_quarter','cfo_ttm','cfo_ytd_same_doc','cfo_ytd_same_doc_prior_year','assets','assets_average','cfo_assets_ttm','observation_document','cfo_ttm__route_class','cfo_quarter__route_class','net_income_total_ttm']
p=pd.read_parquet(P,columns=[c for c in pc if c in sch])
ids=b[b.name.str.contains('MAGAZINE LUIZA|Casas Bahia|PETTENATI|YDUQS',case=False,na=False)][['company_id','name']].drop_duplicates()
print(ids)
for c,n in ids.itertuples(index=False):
    x=p[(p.company_id==c)].sort_values('reference_date')
    if 'PETTENATI' in n: x=x[x.reference_date.astype(str)>='2024-03']
    elif 'YDUQS' in n: x=x[x.reference_date.astype(str).between('2013-03','2015-06')]
    else: x=x[x.reference_date.astype(str)>='2023-12']
    print(n);print(x.drop(columns=['company_id','observation_document'],errors='ignore').to_string())
l=pd.read_parquet(B+r"\limites_winsorizacao.parquet").query("variable=='cfo_assets_pct'")
print(l.sort_values('signal_date').tail(10)[['signal_date','lower','upper','n','n_sample','changed']].to_string())
print(l.upper.describe())
x=b[b.formation_date.astype(str).str[:10]=='2025-12-31'].nlargest(8,'cfo_assets_pct')[['name','reference_date','cfo_assets_pct','cfo_assets_pct_winsor','cfo_ttm','assets_average','observation_document']]
print(x.to_string())
print(b[b.formation_date.astype(str).str[:10]=='2026-03-31'].nlargest(5,'cfo_assets_pct')[['name','reference_date','cfo_assets_pct','cfo_ttm','assets_average']].to_string())
