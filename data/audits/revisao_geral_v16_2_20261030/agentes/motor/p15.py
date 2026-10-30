import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
c=pl.scan_parquet(cfg['account_controls']).filter(pl.col('treatment_timeline').str.contains('"applied_rule_ids": ["',literal=True)).select('canonical_id','company_id','treatment_timeline').collect(engine='streaming')
print(c.height)
s=pl.scan_parquet(A+"/basic_candidate_accounts_v16.parquet").select('canonical_id','scale').unique().join(c.lazy(),on='canonical_id').collect(engine='streaming')
s=s.with_columns(pl.col('treatment_timeline').str.extract(r'"analytical_scale": "(\w+)"[^}]*\}\]$',1).alias('fim'))
print(s.group_by('scale','fim').agg(pl.len(),pl.col('company_id').n_unique().alias('cias')).sort('len',descending=True))
