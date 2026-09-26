"""Recalculate only observations whose retrospective window intersects controls."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.cotahist_audit import corroborate_sessions
from marketdata.services.liquidity import LiquidityService,year_before
from marketdata.services.quarterly_research import dump,save_table

root=Path('data/research/round8');previous=Path('data/research/round7');cfg=json.loads((previous/'policy_v1.json').read_text(encoding='utf8'))
manifest=json.loads(Path('data/research/round3/manifest.json').read_text(encoding='utf8'));annual=manifest['files']['b3_2025']['path']
calendar=pl.read_parquet(previous/'calendar.parquet');original=calendar;proofs=[]
for month in json.loads((root/'scope_v1.json').read_text(encoding='utf8'))['cotahist_samples']:
    calendar,proof=corroborate_sessions(calendar,annual,root/f'sources/COTAHIST_M{month}.ZIP');proofs.append(proof)
dump(root/'calendar_corroboration.json',proofs);save_table(root/'calendar.parquet',calendar)
quotes=pl.read_parquet(previous/'raw_quotes.parquet');instruments=pl.read_parquet(previous/'instruments.parquet');obs=pl.read_parquet(previous/'observations.parquet')
controls={d for p in proofs for d in p['promoted_dates']};affected=[]
for o in obs.to_dicts():
    if o['knowledge_date'] and any(year_before(o['knowledge_date'])<=d<o['knowledge_date'] for d in controls):affected.append(o)
affected=pl.DataFrame(affected,infer_schema_length=None)
svc=LiquidityService(quotes,instruments,calendar,cfg['start'],cfg['end'],cfg['allowed_bdi'])
c,s=svc.select(affected,cfg['liquidity']);keys=['company_id','reference_date']
oldc=pl.read_parquet(previous/'liquidity_candidates.parquet');olds=pl.read_parquet(previous/'representative_instruments.parquet')
newc=pl.concat([oldc.join(affected.select(keys),on=keys,how='anti'),c],how='vertical_relaxed')
news=pl.concat([olds.join(affected.select(keys),on=keys,how='anti'),s],how='vertical_relaxed')
save_table(root/'liquidity_candidates.parquet',newc);save_table(root/'representative_instruments.parquet',news)
comparison=olds.rename({'instrument_id':'instrument_before','status':'status_before'}).select(*keys,'instrument_before','status_before').join(news.select(*keys,pl.col('instrument_id').alias('instrument_after'),pl.col('status').alias('status_after')),on=keys)
save_table(root/'liquidity_before_after.parquet',comparison);comparison.write_csv(root/'liquidity_before_after.csv')
# Reconstruct the withdrawn preliminary assumption, solely to enumerate its 179 losses.
unrestricted=LiquidityService(quotes,instruments,original.with_columns(pl.lit(True).alias('source_complete')),cfg['start'],cfg['end'],cfg['allowed_bdi'])
_,pre=unrestricted.select(affected,cfg['liquidity'])
diagnostic=pre.select(*keys,pl.col('instrument_id').alias('preliminary_instrument')).join(comparison,on=keys)
lost=diagnostic.filter(pl.col('preliminary_instrument').is_not_null() & pl.col('instrument_before').is_null())
save_table(root/'previous_179_cases.parquet',lost);lost.write_csv(root/'previous_179_cases.csv')
summary=dict(observations_recalculated=affected.height,controls_sessions=len(controls),previous_selected=olds.filter(pl.col('status')=='selected').height,
    now_selected=news.filter(pl.col('status')=='selected').height,previously_lost=lost.height,recovered_from_previous_losses=lost.filter(pl.col('instrument_after').is_not_null()).height,
    still_unavailable=lost.filter(pl.col('instrument_after').is_null()).height,unknown_sessions_remaining=calendar.filter(~pl.col('source_complete')).height)
dump(root/'liquidity_summary.json',summary)
metric_fields=['calculable','covered_sessions','coverage_fraction','presence','total_volume','passes_policy']
metric_keys=[*keys,'instrument_id']
metrics=oldc.select(metric_keys+metric_fields).join(newc.select(metric_keys+metric_fields),on=metric_keys,suffix='_after')
changed=metrics.filter(pl.any_horizontal([~pl.col(k).eq_missing(pl.col(k+'_after')) for k in metric_fields]))
changed.write_csv(root/'candidate_metrics_before_after.csv')
recovered=metrics.filter(~pl.col('calculable') & pl.col('calculable_after'))
recovered.write_csv(root/'recovered_liquidity_candidates.csv')
dump(root/'candidate_metrics_summary.json',dict(before_candidates=oldc.height,after_candidates=newc.height,
    before_calculable=oldc['calculable'].sum(),after_calculable=newc['calculable'].sum(),metric_rows_changed=changed.height,
    recovered_candidates=recovered.height,recovered_company_periods=recovered.select(keys).unique().height,
    recovered_companies=recovered['company_id'].n_unique()))
rows=[]
fund=pl.read_parquet(previous/'fundamentals_conservative.parquet').select('company_id','reference_date','variable','value').pivot(on='variable',index=keys,values='value')
for label,choices,candidates in [('before',olds,oldc),('after',news,newc)]:
    selected=choices.join(candidates,on=[*keys,'instrument_id'],how='left',suffix='_candidate').join(fund,on=keys,how='left')
    for combination,variables in cfg['joint_sets'].items():
        base=selected.filter(pl.all_horizontal([pl.col(v).is_not_null() for v in variables]) & pl.col('instrument_id').is_not_null())
        for threshold in [0,.5,.8,.95]:
            sub=base.filter(pl.col('presence')>=threshold);rows.append(dict(stage=label,combination=combination,presence=threshold,observations=sub.height,companies=sub['company_id'].n_unique()))
pl.DataFrame(rows).write_csv(root/'joint_liquidity_comparison.csv');print(json.dumps(summary),flush=True)
