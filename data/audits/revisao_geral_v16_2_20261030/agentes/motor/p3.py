import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
z=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/zeros.parquet').filter(~pl.col('marcado'),~pl.col('ausencia'),~pl.col('na_politica'))
ids=z.select('canonical_id','company_id','document_key','start_date','end_date','exercise_order','account_code','account_name',pl.col('ind_value').cast(pl.Float64))
cos=ids['company_id'].unique().to_list()
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
core=['revenue_ttm','ebit_ttm','cfo_ttm','net_income_total_ttm','net_income_owners_ttm','revenue_quarter','ebit_quarter','cfo_quarter','net_income_total_quarter','revenue_ttm_yoy','ebit_ttm_yoy','cfo_ttm_yoy','net_income_total_ttm_yoy']
s=pl.scan_parquet(p).filter(pl.col('company_id').is_in(cos),pl.col('value').is_not_null(),pl.col('variable').is_in(core)).select('company_id','reference_date','variable','value','calculation_route','consolidated','canonical_components')
long=s.explode('canonical_components').rename({'canonical_components':'canonical_id'}).join(ids.lazy().drop('company_id'),on='canonical_id').collect(engine='streaming')
long.write_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/zeros_uso.parquet')
g=long.group_by('company_id').agg(pl.struct('reference_date','variable').n_unique().alias('celulas'),pl.col('reference_date').min().alias('ini'),pl.col('reference_date').max().alias('fim'),pl.col('ind_value').abs().max().alias('max_ind'),pl.col('exercise_order').unique().sort().str.join('/').alias('ordem')).sort('celulas',descending=True)
for r in g.iter_rows(named=True): print(r)
print('total celulas',long.select(pl.struct('company_id','reference_date','variable').n_unique()).item())
# empresas com zero sem uso
print('sem uso', sorted(set(cos)-set(g['company_id'].to_list())))
