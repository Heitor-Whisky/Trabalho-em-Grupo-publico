"""Bounded local impact sample. Does not rebuild or publish any research panel."""
from pathlib import Path
import argparse,sys,json
import polars as pl

REPO=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--implementation',type=Path,default=REPO);p.add_argument('--output',type=Path,required=True);p.add_argument('--label',choices=['before','after'],required=True)
p.add_argument('--complete-gpa',action='store_true',help='Compare all local GPA periods already inventoried by verify_comparative_real_routes')
a=p.parse_args();sys.path.insert(0,str(a.implementation.resolve()))
from marketdata.analytics.statements import select_periods

# This is an explicit audit sample, not an application rule or selection filter.
ids=['BR_CVM_014826','BR_CVM_005410','BR_CVM_009512','BR_CVM_004170']
source=pl.read_parquet(a.output/'GPA_complete_local_input.parquet') if a.complete_gpa else pl.concat([pl.scan_parquet(REPO/f'data/research/round3/full/demonstracoes/{kind}_{year}.parquet')
    .filter(pl.col('company_id').is_in(ids)&pl.col('statement_type').is_in(['DRE','DFC_MI','DFC_MD']))
    .collect() for kind in ['itr','dfp'] for year in [2021,2022,2023]],how='diagonal_relaxed')
out=select_periods(source,'quarterly')
a.output.mkdir(parents=True,exist_ok=True)
prefix='complete_GPA' if a.complete_gpa else 'scope'
out.write_parquet(a.output/f'{prefix}_{a.label}.parquet')
if a.label=='after':
    before=pl.read_parquet(a.output/f'{prefix}_before.parquet')
    from comparative_impact import compare_statements
    result=compare_statements(before,out)
    result.write_parquet(a.output/f'{prefix}_impact.parquet')
    result.filter(pl.col('changed')).write_csv(a.output/f'{prefix}_changed.csv')
    summary=result.group_by('company_id').agg(pl.len().alias('cells'),pl.col('value_before').is_not_null().sum().alias('available_before'),pl.col('value_after').is_not_null().sum().alias('available_after'),pl.col('changed').sum().alias('changed')).sort('company_id')
    summary.write_csv(a.output/f'{prefix}_summary.csv');print(summary)
