import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(60); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
T='C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/'
form=pl.scan_parquet(R+"/data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet")
n=form.collect_schema().names()
print([c for c in n if 'revenue' in c or 'cfo' in c or 'ebit' in c][:20], [c for c in n if 'base' in c or 'amostra' in c or 'inclu' in c][:20])
fk=form.select('company_id','reference_date').unique().collect()
print('formacao chaves',fk.height)
d=pl.read_parquet(T+'conflitos.parquet')
print('conflitos em linhas da formacao',d.join(fk,on=['company_id','reference_date']).group_by('variable').agg(pl.len(),(pl.col('rel')>.05).sum().alias('gt5')))
for c,ref in [('BR_CVM_026069','2022-03-31'),('BR_CVM_026069','2022-06-30'),('BR_CVM_024252','2018-03-31'),('BR_CVM_020184','2013-03-31')]:
    print(c,ref,fk.filter(pl.col('company_id')==c,pl.col('reference_date')==ref).height)
e=pl.read_parquet(R+"/data/exports/v16_2_20261030/empresas_v16_2.parquet")
print(e.columns[:8])
print(e.filter(pl.col('company_id').is_in(['BR_CVM_026069','BR_CVM_015253','BR_CVM_022330','BR_CVM_024252'])).select(e.columns[:4]))
# metodos: detalhe
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
acc=pl.scan_parquet(A+"/current_candidate_accounts_v16.parquet").filter(pl.col('company_id').is_in(['BR_CVM_015253','BR_CVM_022330']),pl.col('account_code')=='6.01',pl.col('statement_type').is_in(['DFC_MI','DFC_MD'])).select('company_id','document_key','statement_type','consolidated','start_date','end_date','exercise_order','analytic_value').collect()
print(acc.filter(pl.col('end_date')>='2011-01-01',pl.col('end_date')<='2013-12-31').group_by('company_id','consolidated','statement_type').agg(pl.col('end_date').min().alias('ini'),pl.col('end_date').max().alias('fim'),pl.len()).sort('company_id','consolidated','ini'))
w=acc.pivot(on='statement_type',index=['company_id','consolidated','start_date','end_date'],values='analytic_value',aggregate_function='first')
print(w.filter(pl.col('DFC_MI').is_not_null(),pl.col('DFC_MD').is_not_null(),(pl.col('DFC_MI')-pl.col('DFC_MD')).abs()>1000).sort('company_id','end_date').head(14))
L=pl.scan_parquet(p).filter(pl.col('company_id').is_in(['BR_CVM_015253','BR_CVM_022330']),pl.col('variable').is_in(['cfo_ttm','cfo_quarter']),pl.col('reference_date')>='2011-06-30',pl.col('reference_date')<='2013-12-31').select('company_id','reference_date','variable','value','consolidated','calculation_route','reasons').collect().sort('company_id','variable','reference_date')
print(L.select('company_id','reference_date','variable','value','consolidated',pl.col('calculation_route').str.slice(0,24)).head(40))
