import polars as pl, sys
sys.stdout.reconfigure(encoding='utf-8')
l=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/zeros_uso.parquet')
for c in ['BR_CVM_026069','BR_CVM_024252','BR_CVM_020540','BR_CVM_021776','BR_CVM_020184']:
    print('==',c)
    for r in l.filter(pl.col('company_id')==c).sort('reference_date','variable').iter_rows(named=True):
        print(r['reference_date'],r['variable'],r['value'],r['calculation_route'][:28],'doc',r['document_key'].split('|',1)[1],r['start_date'],r['end_date'],r['exercise_order'],r['account_code'],'ind',r['ind_value'])
