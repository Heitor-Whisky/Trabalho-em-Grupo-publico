import polars as pl, json, sys, time
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(60); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
core=['revenue_ttm','ebit_ttm','cfo_ttm','net_income_total_ttm','net_income_owners_ttm']
t=time.time()
c=pl.col('calculation_json')
s=pl.scan_parquet(p).filter(pl.col('calculation_route')=='sum_four_accepted_observation_quarters',pl.col('variable').is_in(core),pl.col('calculation_warnings').list.contains('existing_ttm_scope_or_conflict_requires_resolution')).select(
 'company_id','reference_date','variable','value',
 c.str.len_bytes().alias('n'),
 c.str.contains('"comparison": "conflict"',literal=True).alias('conflict'),
 c.str.contains('"comparison": "no_valid_route"',literal=True).alias('no_valid'),
 c.str.contains('"comparison": "single_valid_route"',literal=True).alias('single'),
 c.str.contains('"comparison": "reconciled"',literal=True).alias('reconciled'),
 c.str.contains('ttm_constituent_reconciliation_conflict',literal=True).alias('constituent'),
 c.str.contains('valid_ttm_routes_disagree',literal=True).alias('ttm_disagree'),
 c.str.contains('direct_derived_disagreement',literal=True).alias('dd'),
 c.str.contains('"operand_period_restated"',literal=True).alias('op_rest'),
 c.str.contains('"reported_period_reconciliation_conflict"',literal=True).alias('recon'),
 c.str.contains('incompatible_comparative_accounting_basis',literal=True).alias('incompat'),
 c.str.contains('reported_exact_twelve_months"',literal=True).alias('r12'),
)
a=s.collect(engine='streaming')
print(time.time()-t,a.height,a['n'].sum()/1e6)
print(a.group_by('variable').len())
print(a.select(pl.col(['conflict','no_valid','single','reconciled','constituent','ttm_disagree','dd','op_rest','recon','incompat']).sum()))
print(a.group_by('conflict','constituent','ttm_disagree','dd','incompat','op_rest','recon').len().sort('len',descending=True).head(20))
print(a.filter('conflict').sort('company_id','reference_date').select('company_id','reference_date','variable','value','constituent','ttm_disagree','dd').head(15))
a.write_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/aceitas_flags.parquet')
