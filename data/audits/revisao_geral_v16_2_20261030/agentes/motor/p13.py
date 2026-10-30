import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_width_chars(170)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
b=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet")
t=b.filter(pl.col('statement_type')=='BPA',pl.col('account_code')=='1',pl.col('exercise_order')=='ÚLTIMO',pl.col('end_date')==pl.col('reference_date')).select('company_id','document_key','reference_date','filing_version','filing_date','consolidated','analytic_value','scale').collect()
# zero consolidado com individual nao zero
c=t.filter(pl.col('consolidated')==True,pl.col('analytic_value')==0)
i=t.filter(pl.col('consolidated')==False,pl.col('analytic_value')!=0).select('document_key',pl.col('analytic_value').alias('ind'))
z=c.join(i,on='document_key')
pol=json.load(open(R+"/data/audits/v16_2_20261030/scope_policy_v16_2.json",encoding='utf8'))
abs_=set(e['document_key'] for e in pol['documented_consolidated_absence'])|set(e['document_key'] for e in pol['individual_for_series_consistency'])
z=z.with_columns(pl.col('document_key').is_in(list(abs_)).alias('na_lista'))
print('BPA total consolidado zero com individual nao zero',z.height,z['na_lista'].sum())
print(z.filter(~pl.col('na_lista')).select('document_key',pl.col('ind').cast(pl.Float64)).sort('document_key'))
# escala do documento diferente da vizinhanca
s=t.group_by('company_id','reference_date','document_key','filing_date').agg(pl.col('scale').first(),pl.col('analytic_value').filter(pl.col('analytic_value')!=0).first().cast(pl.Float64).alias('v')).sort('company_id','reference_date','filing_date')
s=s.with_columns(pl.col('scale').shift(1).over('company_id').alias('sp'),pl.col('scale').shift(-1).over('company_id').alias('sn'),pl.col('v').shift(1).over('company_id').alias('vp'),pl.col('v').shift(-1).over('company_id').alias('vn'))
x=s.filter(pl.col('scale')!=pl.col('sp'),((pl.col('v')/pl.col('vp')).abs()<1/100)|((pl.col('v')/pl.col('vp')).abs()>100))
print(x.select(pl.col('document_key').str.slice(7,34),'scale','sp','sn','v','vp','vn'))
# Armac na base?
m=pl.scan_parquet(R+"/data/audits/didatico_v16_2_20261030/metadados_v16_2.parquet")
print(m.collect_schema().names()[:12])
print(m.filter(pl.col('company_id').is_in(['BR_CVM_026069','BR_CVM_018368']),pl.col('reference_date').is_in(['2022-03-31','2022-06-30','2023-12-31'])).select(m.collect_schema().names()[:6]).collect().head(6))
a=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/aceitas.parquet').filter(~pl.col('variable').str.starts_with('round7__'))
print('aceitas sem round7',a.height, a.filter(pl.col('accepted_series_source_scopes').list.len()>1).height, a.filter(pl.col('accepted_series_source_scopes').list.len()>1)['company_id'].n_unique())
print(a.filter(pl.col('accepted_series_source_scopes').list.len()>1,pl.col('variable').is_in(['revenue_ttm','ebit_ttm','cfo_ttm','net_income_total_ttm'])).group_by('variable').len())
