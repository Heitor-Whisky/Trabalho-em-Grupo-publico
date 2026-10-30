import polars as pl, json, sys, time
sys.stdout.reconfigure(encoding='utf-8')
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
c='BR_CVM_022691'
p=R+r"\data\audits\v16_2_20261030\pit\reintegrado\analytical_long.parquet"
s=pl.scan_parquet(p)
names=s.collect_schema().names()
print(len(names), names)
t=time.time()
f=s.filter(pl.col('company_id')==c, pl.col('reference_date')>='2016-09-30', pl.col('reference_date')<='2018-06-30',
  pl.col('variable').is_in(['cfo_quarter','cfo_ttm','ebit_quarter','ebit_ttm','revenue_ttm'])).select(
  'reference_date','variable','value','consolidated','knowledge_date','calculation_route','reasons','calculation_warnings','accepted_series_source_scopes','result_available_from','component_documents').collect(engine='streaming')
print(time.time()-t, f.height)
for r in f.sort('variable','reference_date').iter_rows(named=True):
    print(r['reference_date'],r['variable'],r['value'],r['consolidated'],r['knowledge_date'],r['calculation_route'],r['reasons'][:3],r['accepted_series_source_scopes'],[w for w in (r['calculation_warnings'] or []) if 'accepted' in w or 'exist' in w][:3],r['result_available_from'],[d.split('|')[-1] for d in r['component_documents']])
