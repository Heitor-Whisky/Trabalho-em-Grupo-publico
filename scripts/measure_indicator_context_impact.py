"""Bounded before/after experiment on frozen local inputs; never publishes a panel."""
from pathlib import Path
import argparse,json,sys
import polars as pl

REPO=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--implementation',type=Path,default=REPO)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--label',choices=['before','after'],required=True)
a=p.parse_args();sys.path.insert(0,str(a.implementation.resolve()))
from marketdata.services.quarterly_research import QuarterlyResearch
from marketdata.utils.files import compute_file_sha256

# Explicit audit sample, not a production mapping or a research inclusion rule.
ids=['BR_CVM_014826','BR_CVM_005410','BR_CVM_009512','BR_CVM_004170']
frozen=REPO/'data/exports/mestrado_20260916_200025/painel_validado_v4'
inputs=[frozen/'basic_config.json',frozen/'account_controls.parquet',
        REPO/'data/research/round6/candidate_accounts.parquet',REPO/'data/research/round6/documents.parquet']
hashes={str(f):compute_file_sha256(f) for f in inputs}
cfg=json.loads(inputs[0].read_text(encoding='utf8'));cfg['output']=str(a.output/f'indicator_{a.label}')
a.output.mkdir(parents=True,exist_ok=True)
config=a.output/f'indicator_{a.label}_config.json';config.write_text(json.dumps(cfg,indent=2),encoding='utf8')
service=QuarterlyResearch(config)
accounts=pl.scan_parquet(inputs[2]).filter(pl.col('company_id').is_in(ids)).collect()
documents=pl.scan_parquet(inputs[3]).filter(pl.col('company_id').is_in(ids)).collect()
rows=[]
for cid in ids:
    ac=accounts.filter(pl.col('company_id')==cid).to_dicts()
    docs=documents.filter(pl.col('company_id')==cid).to_dicts()
    for obs in service.observations(docs):
        if '2021-01-01'<=obs['reference_date']<='2023-12-31':rows.extend(service.transform(ac,docs,obs))
    print(a.label,cid,len(rows),flush=True)
result=pl.DataFrame(rows,infer_schema_length=None)
result.write_parquet(a.output/f'indicators_{a.label}.parquet')
for f,h in hashes.items():assert compute_file_sha256(Path(f))==h,f
(a.output/f'indicator_{a.label}_manifest.json').write_text(json.dumps({'inputs':hashes,'companies':ids,
    'observed_reference_period':['2021-01-01','2023-12-31'],'context':'all frozen local periods, filtered by each observation cutoff',
    'methodology':'frozen basic_config; output path only changed','input_hashes_unchanged':True},indent=2),encoding='utf8')
if a.label=='after':
    before=pl.read_parquet(a.output/'indicators_before.parquet')
    keys=['company_id','reference_date','variable']
    for f in [before,result]:assert f.select(keys).unique().height==f.height
    comparison=before.select(*keys,pl.col('value').alias('value_before'),pl.col('reasons').alias('reasons_before')).join(
        result.select(*keys,pl.col('value').alias('value_after'),pl.col('reasons').alias('reasons_after'),
            'knowledge_date','observation_document','canonical_components','calculation_json'),on=keys,validate='1:1')
    comparison=comparison.with_columns((~pl.col('value_before').eq_missing(pl.col('value_after'))).alias('changed'))
    comparison.write_parquet(a.output/'indicator_impact.parquet')
    changed=comparison.filter(pl.col('changed'))
    changed.with_columns(pl.col('reasons_before','reasons_after','canonical_components').list.join(';')).write_csv(a.output/'indicator_changed.csv')
    summary=comparison.group_by('company_id').agg(pl.len().alias('cells'),pl.col('reference_date').n_unique().alias('observations'),
        pl.col('value_before').is_not_null().sum().alias('available_before'),pl.col('value_after').is_not_null().sum().alias('available_after'),
        pl.col('changed').sum().alias('changed')).sort('company_id')
    summary.write_csv(a.output/'indicator_summary.csv');print(summary)
