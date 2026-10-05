import pandas as pd, pyarrow.parquet as pq, os, glob, polars as pl
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',300); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
u=pd.read_parquet('data/research/round15/universo_v11.parquet')
print(u.columns.tolist())
nov=['BR_CVM_025011','BR_CVM_025640','BR_CVM_026620']
print(u[u.company_id.isin(nov)].T)
d=pq.read_table('data/audits/v11_20261004/documents_v11.parquet').to_pandas()
print(d.columns.tolist())
g=d[d.company_id.isin(nov)].sort_values(['company_id','reference_date','filing_version'])
print(g[['company_id','reference_date','document_type','filing_version','filing_date']+[c for c in g.columns if 'knowledge' in c or 'receb' in c][:3]].to_string(index=False))
