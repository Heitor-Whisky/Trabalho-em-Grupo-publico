"""Twelve independent monthly controls and only affected liquidity windows."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.cotahist_audit import corroborate_sessions
from marketdata.services.liquidity import LiquidityService,year_before
from marketdata.services.quarterly_research import dump,save_table

root=Path('data/research/round9');base=Path('data/research/round7');prior=Path('data/research/round8')
cfg=json.loads((base/'policy_v1.json').read_text(encoding='utf8'))
annual=prior/'sources/COTAHIST_A2025.ZIP';cal=pl.read_parquet(prior/'calendar.parquet');proofs=[]
for month in range(1,13):
    source=(prior if month in (1,6,12) else root)/'sources'/f'COTAHIST_M{month:02}2025.ZIP'
    try:
        cal,proof=corroborate_sessions(cal,annual,source);proof['month']=month
        print('Corroborado',month,len(proof['promoted_dates']),flush=True)
    except Exception as exc:proof=dict(month=month,status='not_corroborated',error=str(exc));print(proof,flush=True)
    proofs.append(proof);dump(root/'monthly_controls.json',proofs)
save_table(root/'calendar.parquet',cal)
dates=sorted({d for p in proofs for d in p.get('promoted_dates',[])})
obs=pl.read_parquet(base/'observations.parquet');affected=pl.DataFrame([o for o in obs.to_dicts() if o['knowledge_date'] and any(year_before(o['knowledge_date'])<=d<o['knowledge_date'] for d in dates)],infer_schema_length=None)
service=LiquidityService(pl.read_parquet(base/'raw_quotes.parquet'),pl.read_parquet(base/'instruments.parquet'),cal,cfg['start'],cfg['end'],cfg['allowed_bdi'])
c,s=service.select(affected,cfg['liquidity']);keys=['company_id','reference_date']
oldc=pl.read_parquet(prior/'liquidity_candidates.parquet');olds=pl.read_parquet(prior/'representative_instruments.parquet')
newc=pl.concat([oldc.join(affected.select(keys),on=keys,how='anti'),c],how='vertical_relaxed')
news=pl.concat([olds.join(affected.select(keys),on=keys,how='anti'),s],how='vertical_relaxed')
save_table(root/'liquidity_candidates.parquet',newc);save_table(root/'representative_instruments.parquet',news)
compare=olds.select(*keys,pl.col('instrument_id').alias('instrument_before')).join(news.select(*keys,pl.col('instrument_id').alias('instrument_after')),on=keys)
compare.write_csv(root/'selection_before_after.csv')
lost=pl.read_parquet(prior/'previous_179_cases.parquet').select(keys).join(compare,on=keys);lost.write_csv(root/'previous_179_cases.csv')
sessions=cal.filter(pl.col('date').cast(pl.String).str.starts_with('2025'))
summary=dict(valid_months=sum('promoted_dates' in p for p in proofs),corroborated_dates=len(dates),expected_calendar_sessions=sessions.height,
    uncorroborated_expected_dates=sessions.filter(~pl.col('source_complete'))['date'].cast(pl.String).to_list(),
    observations_recalculated=affected.height,before_calculable=oldc['calculable'].sum(),after_calculable=newc['calculable'].sum(),
    before_selected=olds.filter(pl.col('status')=='selected').height,after_selected=news.filter(pl.col('status')=='selected').height,
    recovered_previously_179=lost.filter(pl.col('instrument_after').is_not_null()).height,
    choices_changed=compare.filter(~pl.col('instrument_before').eq_missing(pl.col('instrument_after'))).height)
dump(root/'liquidity_summary.json',summary);print(summary,flush=True)
