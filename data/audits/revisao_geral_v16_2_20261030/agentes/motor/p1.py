import polars as pl, json, sys, os
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(70); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(45); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
cand=A+"/current_candidate_accounts_v16.parquet"
print(os.path.getsize(cand)/1e6,'MB')
s=pl.scan_parquet(cand)
keep=['canonical_id','company_id','document_key','document_type','reference_date','filing_version','filing_date','statement_type','consolidated','account_code','account_name','start_date','end_date','exercise_order','analytic_value','quality_status']
names=s.collect_schema().names()
print([k for k in keep if k not in names])
# fluxos totais: receita 3.01, EBIT 3.05, lucro 3.11, FCO 6.01; zero no consolidado
base=s.filter(pl.col('statement_type').is_in(['DRE','DFC_MI','DFC_MD']),pl.col('account_code').is_in(['3.01','3.05','3.11','6.01']),pl.col('start_date').is_not_null()).select(keep)
z=base.filter(pl.col('consolidated')==True, pl.col('analytic_value')==0).collect(engine='streaming')
print('zeros consolidados',z.height, z.group_by('exercise_order').len())
ind=base.filter(pl.col('consolidated')==False, pl.col('analytic_value')!=0).select('document_key','statement_type','account_code','start_date','end_date',pl.col('analytic_value').alias('ind_value')).collect(engine='streaming')
j=z.join(ind,on=['document_key','statement_type','account_code','start_date','end_date'])
print('zero cons com individual nao zero',j.height, j['document_key'].n_unique())
ctrl=pl.scan_parquet(json.load(open(A+"/current_config_v16.json",encoding='utf8'))['account_controls']).select('canonical_id','treatment_timeline').join(j.lazy().select('canonical_id'),on='canonical_id',how='semi').collect(engine='streaming')
j=j.join(ctrl,on='canonical_id',how='left').with_columns(pl.col('treatment_timeline').fill_null('').str.contains('documented_window_not_reported').alias('marcado'))
pol=json.load(open(R+"/data/audits/v16_2_20261030/scope_policy_v16_2.json",encoding='utf8'))
ent=set(e['document_key'] for e in pol['operand_level_individual_equivalent'])
abs_=set(e['document_key'] for e in pol['documented_consolidated_absence'])|set(e['document_key'] for e in pol['individual_for_series_consistency'])
wins=set()
for e in pol['operand_level_individual_equivalent']:
    for w in e['restricted_windows']:
        for st in w['statements'].split(','):
            wins.add((e['document_key'],w['start_date'],w['end_date'],w['exercise_order'],st.split(':')[0]))
j=j.with_columns(pl.struct('document_key','start_date','end_date','exercise_order','statement_type').map_elements(lambda r:(r['document_key'],r['start_date'],r['end_date'],r['exercise_order'],r['statement_type']) in wins,return_dtype=pl.Boolean).alias('na_politica'),
                 pl.col('document_key').is_in(list(abs_)).alias('ausencia'))
print(j.group_by('marcado','na_politica','ausencia').agg(pl.len(),pl.col('document_key').n_unique().alias('docs'),pl.col('company_id').n_unique().alias('cias')).sort('len',descending=True))
j.drop('treatment_timeline').write_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/zeros.parquet')
fora=j.filter(~pl.col('marcado'),~pl.col('na_politica'),~pl.col('ausencia'))
print(fora.group_by('company_id','document_key','start_date','end_date','exercise_order').agg(pl.col('account_code').sort().str.join(','),pl.col('ind_value').max()).sort('company_id','start_date').head(60))
print(fora.select(pl.struct('company_id','document_key','start_date','end_date').n_unique()))
