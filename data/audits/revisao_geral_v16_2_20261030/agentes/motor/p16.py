import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
print([e for e in cfg['method_invariant_cash_flow_totals']['exclude'] if e['company_id'] in('BR_CVM_022330','BR_CVM_015253')])
b=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet")
t=b.filter(pl.col('statement_type')=='BPA',pl.col('account_code')=='1',pl.col('exercise_order')=='ÚLTIMO',pl.col('end_date')==pl.col('reference_date')).select('canonical_id','company_id','document_key','reference_date','filing_date','consolidated','analytic_value','scale').collect()
ctrl=pl.scan_parquet(cfg['account_controls']).select('canonical_id','treatment_timeline').join(t.lazy().select('canonical_id'),on='canonical_id',how='semi').collect(engine='streaming')
t=t.join(ctrl,on='canonical_id',how='left').with_columns(pl.col('treatment_timeline').fill_null('').str.contains('"applied_rule_ids": ["',literal=True).alias('regra'))
s=t.group_by('company_id','reference_date','document_key','filing_date').agg(pl.col('scale').first(),pl.col('regra').any(),pl.col('analytic_value').filter(pl.col('analytic_value')!=0).first().cast(pl.Float64).alias('v')).sort('company_id','reference_date','filing_date')
s=s.with_columns(pl.col('scale').shift(1).over('company_id').alias('sp'),pl.col('scale').shift(-1).over('company_id').alias('sn'),pl.col('v').shift(1).over('company_id').alias('vp'),pl.col('v').shift(-1).over('company_id').alias('vn'))
x=s.filter(pl.col('scale')!=pl.col('sp'),(pl.col('v')/pl.col('vp')).abs().is_between(1/3000,1/300)|(pl.col('v')/pl.col('vp')).abs().is_between(300,3000))
print('trocas ~1000x',x.height,'cias',x['company_id'].n_unique(),'com regra',x['regra'].sum())
p=pl.read_parquet(R+"/data/exports/v16_2_20261030/painel_fundamentos.parquet",columns=['company_id','reference_date','assets','equity'])
# documentos UNIDADE com regra ausente
u=x.filter(~pl.col('regra'))
print(u.select(pl.col('document_key').str.slice(7,32),'scale','sp','sn','v','vp','vn').to_pandas().to_string())
y=u.join(p,on=['company_id','reference_date'],how='left').with_columns((pl.col('assets')/pl.col('v')).alias('painel_sobre_bruto'))
print(y.select(pl.col('document_key').str.slice(7,32),'assets','painel_sobre_bruto').to_pandas().to_string())
print(p.filter(pl.col('company_id')=='BR_CVM_021393',pl.col('reference_date').is_in(['2021-12-31','2022-12-31','2023-12-31','2024-12-31'])).to_pandas().to_string())
