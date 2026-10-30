import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(90); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_width_chars(200)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
z=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/zeros.parquet').filter(~pl.col('marcado'),~pl.col('ausencia'))
print(z.height, z['company_id'].n_unique())
ids=z.select('canonical_id','na_politica','document_key','start_date','end_date','exercise_order','account_code',pl.col('ind_value').cast(pl.Float64))
cos=ids.join(z.select('canonical_id','company_id'),on='canonical_id')['company_id'].unique().to_list()
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
s=pl.scan_parquet(p).filter(pl.col('company_id').is_in(cos),pl.col('value').is_not_null()).select('company_id','reference_date','variable','value','calculation_route','canonical_components','hypothesis_dependent')
long=s.explode('canonical_components').rename({'canonical_components':'canonical_id'}).join(ids.lazy(),on='canonical_id').collect(engine='streaming')
print(long.height)
core=['revenue_ttm','ebit_ttm','cfo_ttm','net_income_total_ttm','net_income_owners_ttm','revenue_quarter','ebit_quarter','cfo_quarter','net_income_total_quarter','revenue_ttm_yoy','ebit_ttm_yoy','cfo_ttm_yoy','net_income_total_ttm_yoy','revenue_ttm_prior_year_at_current_cutoff']
long2=long.filter(pl.col('na_politica')==False)
print(long2.group_by('variable').len().sort('len',descending=True).head(30))
print(long2.filter(pl.col('variable').is_in(core)).select('company_id','reference_date','variable','value','calculation_route','document_key','start_date','end_date','exercise_order','account_code','ind_value').sort('company_id','reference_date','variable').head(80))
