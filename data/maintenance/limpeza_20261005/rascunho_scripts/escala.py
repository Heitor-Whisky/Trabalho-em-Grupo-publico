import pandas as pd, numpy as np, pyarrow.parquet as pq, os
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_columns',40)
o=pq.read_table('data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet',columns=['company_id','name','formation_date','reference_date','ticker','included_main','primary_exclusion','assets','assets_prior_year_at_current_cutoff','ln_assets','roa_pct']).to_pandas()
for cid,refs in [('BR_CVM_022519',['2011-03-31']),('BR_CVM_020184',['2012-03-31']),('BR_CVM_022608',['2014-03-31']),('BR_CVM_007811',['2019-03-31','2019-06-30','2019-09-30']),('BR_CVM_019658',['2017-09-30']),('BR_CVM_006815',['2011-06-30']),('BR_CVM_023426',['2026-03-31']),('BR_CVM_023574',['2014-09-30']),('BR_CVM_008672',['2012-12-31'])]:
    g=o[(o.company_id==cid)&(o.reference_date.isin(refs))]
    print(cid, g[['name','formation_date','reference_date','included_main','primary_exclusion','assets','ln_assets','roa_pct']].to_string(index=False,header=False) if len(g) else 'sem linha')
