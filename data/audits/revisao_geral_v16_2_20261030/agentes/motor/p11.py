import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
e=pl.read_parquet(R+"/data/exports/v16_2_20261030/empresas_v16_2.parquet").select('company_id','name')
p=pl.scan_parquet(R+"/data/exports/v16_2_20261030/painel_fundamentos.parquet")
w=p.select('company_id','reference_date','assets','equity','revenue_ttm').collect().sort('company_id','reference_date')
x=w.with_columns(pl.col('assets').shift(1).over('company_id').alias('prev'),pl.col('assets').shift(-1).over('company_id').alias('next')).with_columns((pl.col('assets')/pl.col('prev')).alias('r')).filter(pl.col('prev').is_not_null(),((pl.col('r').abs()>=200)|(pl.col('r').abs()<=1/200)))
x=x.join(e,on='company_id',how='left')
for r in x.iter_rows(named=True):
    print(r['company_id'],(r['name'] or '')[:30],r['reference_date'],'prev',r['prev'],'assets',r['assets'],'next',r['next'],'eq',r['equity'],'r',round(r['r'],5) if r['r']==r['r'] and abs(r['r'])<1e12 else r['r'])
# formacao?
form=pl.scan_parquet(R+"/data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet").select('company_id','reference_date').unique().collect()
print('na formacao',x.select('company_id','reference_date').join(form,on=['company_id','reference_date']).height,'de',x.height)
ca=pl.scan_parquet(A+"/current_candidate_accounts_v16.parquet").filter(pl.col('company_id').is_in(['BR_CVM_010960','BR_CVM_016705','BR_CVM_018368']),pl.col('statement_type')=='BPA',pl.col('account_code')=='1',pl.col('exercise_order')=='ÚLTIMO').select('company_id','document_key','consolidated','end_date','analytic_value','scale','quality_status','value_original_canonical','filing_date').collect()
print(ca.filter(((pl.col('company_id')=='BR_CVM_010960')&(pl.col('end_date').is_between(pl.lit('2019-12-31'),pl.lit('2020-06-30'))))|((pl.col('company_id')=='BR_CVM_016705')&(pl.col('end_date')>='2022-12-31'))|((pl.col('company_id')=='BR_CVM_018368')&(pl.col('end_date').is_between(pl.lit('2023-09-30'),pl.lit('2024-03-31'))))).sort('company_id','end_date','consolidated').select(pl.col('document_key').str.slice(7,30),'consolidated','end_date','analytic_value','scale','quality_status').to_pandas().to_string())
