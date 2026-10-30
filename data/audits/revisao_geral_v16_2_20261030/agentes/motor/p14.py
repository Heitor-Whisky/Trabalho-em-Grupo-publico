import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
b=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet")
t=b.filter(pl.col('statement_type')=='BPA',pl.col('account_code')=='1',pl.col('exercise_order')=='ÚLTIMO',pl.col('end_date')==pl.col('reference_date')).select('company_id','document_key','reference_date','consolidated','analytic_value','scale').collect()
c=t.filter(pl.col('consolidated')==True,pl.col('analytic_value')==0)
i=t.filter(pl.col('consolidated')==False,pl.col('analytic_value')!=0).select('document_key',pl.col('analytic_value').alias('ind'))
z=c.join(i,on='document_key')
pol=json.load(open(R+"/data/audits/v16_2_20261030/scope_policy_v16_2.json",encoding='utf8'))
abs_=set(e['document_key'] for e in pol['documented_consolidated_absence'])|set(e['document_key'] for e in pol['individual_for_series_consistency'])
print('BPA1 cons zero, ind !=0:',z.height,'na lista:',z.filter(pl.col('document_key').is_in(list(abs_))).height)
for r in z.filter(~pl.col('document_key').is_in(list(abs_))).sort('document_key').iter_rows(named=True): print(' ',r['document_key'][7:],float(r['ind']))
p=pl.read_parquet(R+"/data/exports/v16_2_20261030/painel_fundamentos.parquet",columns=['company_id','reference_date','assets','equity','revenue_ttm','ebit_quarter','ebit_ttm','net_income_total_ttm','cfo_ttm'])
for c,lo,hi in [('BR_CVM_010960','2019-09-30','2020-06-30'),('BR_CVM_006815','2010-12-31','2011-12-31'),('BR_CVM_023426','2023-03-31','2023-12-31'),('BR_CVM_003549','2023-12-31','2024-06-30')]:
    print(c);print(p.filter(pl.col('company_id')==c,pl.col('reference_date')>=lo,pl.col('reference_date')<=hi).drop('company_id').to_pandas().to_string())
m=pl.scan_parquet(R+"/data/audits/didatico_v16_2_20261030/metadados_v16_2.parquet")
print(m.filter(pl.struct('company_id','reference_date').is_in([{'company_id':'BR_CVM_026069','reference_date':'2022-03-31'},{'company_id':'BR_CVM_018368','reference_date':'2023-12-31'},{'company_id':'BR_CVM_010960','reference_date':'2020-03-31'}]),pl.col('variable').is_in(['revenue_ttm','equity','assets','cfo_ttm','ebit_ttm'])).select('company_id','reference_date','variable','value').collect().to_pandas().to_string())
