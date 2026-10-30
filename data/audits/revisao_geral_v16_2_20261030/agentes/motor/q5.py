import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
c='BR_CVM_022691'
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
def short(v):
    s=json.dumps(v,ensure_ascii=False)
    return s[:200]+('...' if len(s)>200 else '')
for k,v in cfg.items(): print(k,short(v))
s=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet")
print(s.collect_schema().names())
d=pl.scan_parquet(A+"/documents_v16.parquet").filter(pl.col('company_id')==c, pl.col('reference_date')>='2016-03-31', pl.col('reference_date')<='2018-06-30').collect()
print(d.columns)
for r in d.sort('reference_date','filing_version').iter_rows(named=True):
    print(r['document_key'],r['filing_date'],r['receipt_dates'],r['regimes'],r['has_original'],r.get('statements'))
