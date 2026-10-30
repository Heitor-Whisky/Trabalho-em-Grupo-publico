import polars as pl, json, sys, glob, os
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(50); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
A=R+"/data/audits/v16_20261028"
# 1. rotas aceitas: motivos originais e alertas
s=pl.scan_parquet(p).filter(pl.col('calculation_route')=='sum_four_accepted_observation_quarters',pl.col('value').is_not_null()).select('company_id','reference_date','variable','value','calculation_warnings','accepted_series_source_scopes','result_known_at_observation_cutoff','canonical_components')
a=s.collect(engine='streaming')
print('aceitas',a.height,a['company_id'].n_unique())
ex=a.explode('calculation_warnings').group_by('calculation_warnings').agg(pl.len(),pl.col('company_id').n_unique().alias('cias')).sort('len',descending=True)
print(ex)
print(a.with_columns(pl.col('accepted_series_source_scopes').list.join('+').alias('sc')).group_by('sc').len())
print(a.group_by('variable').len().sort('len',descending=True).head(14))
print('nao conhecido no corte',a.filter(pl.col('result_known_at_observation_cutoff')==False).height)
a.drop('canonical_components').write_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/aceitas.parquet')
# 2. metodo DFC por rota aceita de cfo: statement dos componentes
cfo=a.filter(pl.col('variable').is_in(['cfo_ttm','capex_ttm','fcf_ttm'])).select('company_id','reference_date','variable','canonical_components').explode('canonical_components').rename({'canonical_components':'canonical_id'})
acc=pl.scan_parquet(A+"/current_candidate_accounts_v16.parquet").select('canonical_id','statement_type','account_code')
m=cfo.lazy().join(acc,on='canonical_id').filter(pl.col('statement_type').is_in(['DFC_MI','DFC_MD'])).group_by('company_id','reference_date','variable').agg(pl.col('statement_type').unique()).filter(pl.col('statement_type').list.len()>1).collect(engine='streaming')
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
exc={(e['company_id'],e['consolidated']) for e in cfg['method_invariant_cash_flow_totals']['exclude']}
print('rota aceita mistura metodos',m.height,m['company_id'].n_unique())
print(m.with_columns(pl.col('company_id').is_in([c for c,_ in exc]).alias('escopo_excluido')).group_by('escopo_excluido','variable').len())
print(m.with_columns(pl.col('company_id').is_in([c for c,_ in exc]).alias('e')).filter('e').sort('company_id','reference_date').head(20).select('company_id','reference_date','variable'))
print('effective_scope' , cfg['method_invariant_cash_flow_totals'].get('effective_scope'), {k:v for k,v in json.load(open(R+'/data/audits/v16_2_20261030/pit/regeneracao/current_config.json',encoding='utf8')).get('method_invariant_cash_flow_totals',{}).items() if k!='exclude' and k!='rule'})
print('excl',sorted(exc)[:20])
# 3. corrected_scale
c=pl.scan_parquet(cfg['account_controls']).filter(pl.col('treatment_timeline').str.contains('"analytical_scale": "(?:UNIDADE|MILHAO)"')).select('canonical_id','company_id','scale','treatment_timeline').collect(engine='streaming') if 'company_id' in pl.scan_parquet(cfg['account_controls']).collect_schema().names() else None
if c is not None:
    print('analytical_scale em timeline', c.height, c.group_by('scale').len())
