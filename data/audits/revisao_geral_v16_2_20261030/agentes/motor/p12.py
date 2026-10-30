import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(44); pl.Config.set_tbl_width_chars(170)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
b=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet")
print([c for c in b.collect_schema().names() if 'unit' in c or 'scale' in c or 'origin' in c or 'value' in c])
targets=[('BR_CVM_018368','2023-12-31'),('BR_CVM_010960','2020-03-31'),('BR_CVM_021393','2026-03-31'),('BR_CVM_006815','2011-06-30'),('BR_CVM_019313','2016-12-31')]
for c,ref in targets:
    x=b.filter(pl.col('company_id')==c,pl.col('end_date')==ref,pl.col('statement_type').is_in(['BPA','BPP']),pl.col('account_code').is_in(['1','2.03']),pl.col('exercise_order')=='ÚLTIMO').select(pl.col('document_key').str.slice(14,30),'statement_type','consolidated','analytic_value','scale','quality_status').collect()
    print(c,ref);print(x.sort('document_key','statement_type','consolidated'))
d=pl.scan_parquet(A+"/documents_v16.parquet").filter(pl.struct('company_id','reference_date').is_in([{'company_id':c,'reference_date':r} for c,r in targets])).select(pl.col('document_key').str.slice(7,34),'filing_date','regimes','accounting_rows','restricted_accounts').collect()
print(d)
pol=json.load(open(R+"/data/audits/v16_2_20261030/scope_policy_v16_2.json",encoding='utf8'))
print([e['document_key'][7:] for e in pol['documented_consolidated_absence']])
p=pl.scan_parquet(R+"/data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet")
cols=[c for c in ['company_id','reference_date','consolidated','assets','equity','revenue_ttm','ebit_ttm','net_income_total_ttm','revenue_quarter','roa','roe','revenue_ttm_yoy'] if c in p.collect_schema().names()]
print(p.filter(pl.struct('company_id','reference_date').is_in([{'company_id':'BR_CVM_018368','reference_date':r} for r in ['2023-09-30','2023-12-31','2024-03-31']]+[{'company_id':'BR_CVM_021393','reference_date':r} for r in ['2025-12-31','2026-03-31','2026-06-30']]+[{'company_id':'BR_CVM_010960','reference_date':r} for r in ['2019-12-31','2020-03-31']])).select(cols).collect())
