import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(48); pl.Config.set_tbl_width_chars(200)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
c='BR_CVM_022691'
p=R+r"\data\exports\v16_2_20261030\lacunas_internas.parquet"
s=pl.scan_parquet(p).filter(pl.col('company_id')==c, pl.col('reference_date')>='2016-12-31', pl.col('reference_date')<='2018-12-31').collect()
print(s.select('reference_date','variable','primary_cause','primary_operand','causes').sort('reference_date'))
d=R+r"\data\audits\v16_2_20261030\pit\lacunas_final\operandos.parquet"
o=pl.scan_parquet(d).filter(pl.col('company_id')==c, pl.col('reference_date')>='2016-12-31', pl.col('reference_date')<='2018-12-31').collect()
print(o.select('reference_date','variable','role','window_start','window_end','location','document_key').sort('reference_date','variable'))
pol=json.load(open(R+r"\data\audits\v16_2_20261030\scope_policy_v16_2.json",encoding='utf8'))
print({k:(len(v) if isinstance(v,list) else v) for k,v in pol.items()})
for k in ('documented_consolidated_absence','individual_for_series_consistency','operand_level_individual_equivalent'):
    for e in pol.get(k,[]):
        if c in e.get('document_key','') or e.get('company_id')==c:
            print(k,json.dumps(e,ensure_ascii=False)[:1500]);print()
