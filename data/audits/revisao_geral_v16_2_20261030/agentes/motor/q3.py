import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
c='BR_CVM_022691'
d=R+r"\data\audits\v16_2_20261030\pit\lacunas_final\operandos.parquet"
o=pl.scan_parquet(d).filter(pl.col('company_id')==c, pl.col('reference_date')>='2017-03-31', pl.col('reference_date')<='2018-06-30', pl.col('variable').is_in(['cfo_quarter','cfo_ttm','ebit_ttm_yoy','net_income_owners_ttm'])).collect()
for r in o.sort('reference_date','variable').iter_rows(named=True):
    print(r['reference_date'],r['variable'],r['role'],r['window_start'],r['window_end'],r['location'],(r['document_key'] or '')[:50])
pol=json.load(open(R+r"\data\audits\v16_2_20261030\scope_policy_v16_2.json",encoding='utf8'))
print({k:(len(v) if isinstance(v,list) else v) for k,v in pol.items()})
for k in ('documented_consolidated_absence','individual_for_series_consistency','operand_level_individual_equivalent'):
    for e in pol.get(k,[]):
        if c in e.get('document_key','') or e.get('company_id')==c:
            ee={x:y for x,y in e.items() if x not in ('evidence','restricted_windows_v16_1')}
            print(k,json.dumps(ee,ensure_ascii=False)[:1300]);print()
