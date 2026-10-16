import pandas as pd, pyarrow.parquet as pq, os
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',300); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
obs=pq.read_table('data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet',
   columns=['company_id','formation_date','reference_date','ticker','included_main','primary_exclusion','revenue_growth_months','knowledge_date','assets','assets_prior_year_at_current_cutoff','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_growth_pct','roa_pct']).to_pandas()
obs['formation_date']=pd.to_datetime(obs.formation_date)
for cid,a,b in [('BR_CVM_024392','2021-09-30','2024-12-31'),('BR_CVM_024783','2019-09-30','2022-06-30'),('BR_CVM_023264','2013-06-30','2014-09-30'),('BR_CVM_020990','2021-06-30','2024-06-30'),('BR_CVM_019550','2025-06-30','2026-06-30'),('BR_CVM_017450','2016-09-30','2018-06-30'),('BR_CVM_005258','2011-06-30','2013-06-30')]:
    g=obs[(obs.company_id==cid)&(obs.formation_date>=a)&(obs.formation_date<=b)].sort_values('formation_date')
    g=g.assign(ativo_mi=(g.assets/1e6).round(0),ativo12_mi=(g.assets_prior_year_at_current_cutoff/1e6).round(0),rec=(g.revenue_ytd_same_doc/1e6).round(0),recc=(g.revenue_ytd_same_doc_prior_year/1e6).round(0))
    print(cid); print(g[['formation_date','reference_date','knowledge_date','ticker','included_main','primary_exclusion','revenue_growth_months','ativo_mi','ativo12_mi','rec','recc','revenue_growth_pct','roa_pct']].to_string(index=False))
