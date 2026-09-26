"""Frozen-input research orchestration. No current workbook or new extraction."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.quarterly_research import dump, save_table, QuarterlyResearch
from marketdata.services.trading_calendar import observed_calendar
from marketdata.services.liquidity import LiquidityService, passes
from marketdata.utils.files import compute_file_sha256


def table(root, name, frame, csv=False):
    save_table(root / (name + '.parquet'), frame)
    if csv:
        frame.with_columns([pl.col(c).cast(pl.String) for c,t in frame.schema.items() if t.is_nested()]).write_csv(root / (name + '.csv'))


def calendar_stage(cfg):
    root = Path(cfg['output']); (root/'calendar_partitions').mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(cfg['raw_manifest']).read_text(encoding='utf8'))
    frames = []
    for key, f in sorted(manifest['files'].items()):
        if f['kind'] != 'b3': continue
        target = root/'calendar_partitions'/f'{key}.parquet'
        stamp=target.with_suffix('.validation.json')
        code_hash=compute_file_sha256(Path(__file__).parents[1]/'marketdata/services/trading_calendar.py')
        valid=json.loads(stamp.read_text(encoding='utf8')) if stamp.exists() else {}
        if target.exists() and valid.get('code_hash')==code_hash and valid.get('output_hash')==compute_file_sha256(target) and valid.get('source_hash')==compute_file_sha256(Path(f['path']))==f['sha256']:
            df = pl.read_parquet(target)
        else:
            df = observed_calendar(f['path'], f['sha256'],strict_trailer=False)
            save_table(target, df)
            dump(stamp,dict(code_hash=code_hash,output_hash=compute_file_sha256(target),source_hash=f['sha256']))
        frames.append(df)
        print('Calendar',key,df.height,flush=True)
    sessions = pl.concat(frames).sort('date')
    years = sorted({int(d[:4]) for d in sessions['date']})
    if years != list(range(int(cfg['start'][:4]), int(cfg['end'][:4])+1)):
        raise ValueError('Missing annual calendar coverage: refuse to bridge source gaps')
    table(root,'calendar',sessions,True)


def liquidity_stage(cfg):
    root, r5, r6 = (Path(cfg[k]) for k in ['output','round5','round6'])
    companies = pl.read_parquet(r5/'included_companies.parquet')['company_id'].to_list()
    source = pl.read_parquet(r5/'instruments_reference.parquet').filter(pl.col('internal_company_id').is_in(companies) & pl.col('selected'))
    instruments = source.select(pl.col('reference_row_id').alias('instrument_id'),pl.col('internal_company_id').alias('company_id'),
        'ticker','isin',pl.col('primeiro_pregao').alias('valid_from'),pl.col('ultimo_pregao').alias('valid_to'),
        pl.lit('validated').alias('association_status'),'reference_id','source_row','reconciliation_status')
    # Selection was already curated in R5. Do not extend observed endpoints.
    q = pl.read_parquet(str(r5/'prices_released/*.parquet')).rename({'reference_row_id':'instrument_id'})
    table(root,'instruments',instruments)
    table(root,'raw_quotes',q)
    observations = pl.read_parquet(r6/'observations.parquet')
    table(root,'observations',observations)
    dump(root/'market_bundle.json',dict(coverage_start=cfg['start'],coverage_end=cfg['end'],allowed_bdi=cfg['allowed_bdi'],calendar_basis='exchange_wide_COTAHIST_market_010_observed_sessions',source_census='check_calendar_source_complete_per_date'))
    service = LiquidityService(q,instruments,pl.read_parquet(root/'calendar.parquet'),cfg['start'],cfg['end'],cfg['allowed_bdi'])
    candidates, choices = service.select(observations,cfg['liquidity'])
    table(root,'liquidity_candidates',candidates)
    table(root,'representative_instruments',choices,True)
    table(root,'daily_quote_grain',service.daily)
    daily=pl.concat([service.daily_status(inst) for inst in instruments.to_dicts()])
    table(root,'daily_market_coverage',daily)
    table(root,'daily_coverage_summary',daily.group_by('status').agg(pl.len().alias('instrument_sessions'),pl.col('instrument_id').n_unique().alias('instruments')),True)
    dump(root/'liquidity_summary.json',dict(companies=len(companies), observations=observations.height, quotes=q.height,
        instruments=instruments.height,candidates=candidates.height,calculable=candidates.filter(pl.col('calculable')).height,
        selected=choices.filter(pl.col('status')=='selected').height,
        companies_selected=choices.filter(pl.col('status')=='selected')['company_id'].n_unique()))
    print('Liquidity done',flush=True)


def accounting_stage(cfg):
    root, r6 = Path(cfg['output']),Path(cfg['round6'])
    base = pl.read_parquet(r6/'full_fundamentals.parquet')
    disagreement = pl.read_parquet(r6/'direct_derived_disagreements.parquet')
    # No undocumented precision is inferred from MIL or decimal zero padding.
    reviewed = disagreement.with_columns(pl.lit('precision_not_documented_for_all_components').alias('review_status'),
        pl.lit(None,dtype=pl.Float64).alias('documented_tolerance_brl'),pl.lit(False).alias('accepted'))
    table(root,'precision_review',reviewed)
    breaks = json.loads((r6/'accounting_breaks_v1.json').read_text(encoding='utf8'))
    review=json.loads(Path(cfg['accounting_break_review']).read_text(encoding='utf8')) if cfg.get('accounting_break_review') else []
    review_index={(r['company_id'],r['event_id'],r['date']):r for r in review}
    classification=[]
    for b in breaks:
        entry=review_index.get((b['company_id'],b['event_id'],b['date']),{'classification':'insufficient_evidence'})
        classification.append(b|entry|{'base_restriction':True,'sensitivity_restriction':entry['classification']!='preventive_unproven_accounting_break'})
    sensitivity_breaks=[b for b in classification if b['sensitivity_restriction']]
    dump(root/'accounting_break_classification.json',classification)
    qcfg = json.loads((r6/'research_config_v1.json').read_text(encoding='utf8'))
    qcfg.update(output=str(root/'sensitivity_work'),precision_evidence=cfg.get('precision_evidence',{}))
    dump(root/'sensitivity_config.json',qcfg)
    service = QuarterlyResearch(root/'sensitivity_config.json'); service.breaks=sensitivity_breaks
    accounts = pl.read_parquet(r6/'candidate_accounts.parquet'); documents=pl.read_parquet(r6/'documents.parquet')
    revised=base
    evidence=cfg.get('precision_evidence',{})
    if evidence:
        # Only observations depending on an explicitly documented component.
        precision_obs=base.filter(pl.col('canonical_components').list.eval(pl.element().is_in(list(evidence))).list.any()).select('company_id','reference_date').unique()
        precision_output=[];service.breaks=breaks
        for company in sorted(precision_obs['company_id'].unique()):
            periods=set(precision_obs.filter(pl.col('company_id')==company)['reference_date'])
            rows=accounts.filter(pl.col('company_id')==company).to_dicts();docs=documents.filter(pl.col('company_id')==company).to_dicts()
            for obs in service.observations(docs):
                if obs['reference_date'] in periods:precision_output.extend(service.transform(rows,docs,obs))
        if precision_output:
            revised=pl.concat([base.join(precision_obs,on=['company_id','reference_date'],how='anti'),pl.DataFrame(precision_output,infer_schema_length=None)],how='diagonal_relaxed')
        service.breaks=sensitivity_breaks
    table(root,'fundamentals_conservative',revised)
    affected = base.filter(pl.col('reasons').list.contains('external_accounting_break_crossed')).select('company_id','reference_date').unique()
    outputs=[]
    for company in sorted(affected['company_id'].unique()):
        periods=set(affected.filter(pl.col('company_id')==company)['reference_date'])
        path=root/'sensitivity_work'/f'{company}.parquet'
        rows=accounts.filter(pl.col('company_id')==company).to_dicts(); docs=documents.filter(pl.col('company_id')==company).to_dicts()
        result=[]
        for obs in service.observations(docs):
            if obs['reference_date'] in periods: result.extend(service.transform(rows,docs,obs))
        df=pl.DataFrame(result,infer_schema_length=None);save_table(path,df);outputs.append(df)
        print('Sensitivity',company,len(periods),flush=True)
    replacements=pl.concat(outputs,how='diagonal_relaxed') if outputs else base.head(0)
    sensitivity=pl.concat([revised.join(affected,on=['company_id','reference_date'],how='anti'),replacements],how='diagonal_relaxed').sort('company_id','reference_date','variable')
    table(root,'fundamentals_sensitivity',sensitivity)
    keys=['company_id','reference_date','variable']
    comparison=base.select(*keys,pl.col('value').alias('before')).join(sensitivity.select(*keys,pl.col('value').alias('sensitivity')),on=keys).join(revised.select(*keys,pl.col('value').alias('precision_after')),on=keys).with_columns(pl.col('reference_date').str.slice(0,4).alias('year'))
    table(root,'accounting_comparison',comparison)
    for dims,label in [(['variable'],'variable'),(['year','variable'],'year'),(['company_id','variable'],'company')]:
        table(root,'accounting_comparison_'+label,comparison.group_by(dims).agg(pl.len().alias('observations'),pl.col('before').is_not_null().sum().alias('before'),pl.col('precision_after').is_not_null().sum().alias('precision_after'),pl.col('sensitivity').is_not_null().sum().alias('sensitivity')),True)


def joint_stage(cfg):
    root=Path(cfg['output']); candidates=pl.read_parquet(root/'liquidity_candidates.parquet')
    choices=pl.read_parquet(root/'representative_instruments.parquet')
    metrics=choices.join(candidates,on=['company_id','reference_date','instrument_id'],how='left',suffix='_candidate')
    rows=[];loss_rows=[]
    definitions=json.loads((Path(cfg['round6'])/'indicator_dictionary_v1.json').read_text(encoding='utf8'))
    combinations=cfg['joint_sets']|{'individual:'+r['variable']:[r['variable']] for r in definitions['ratios']}
    reason_sets={}
    for r in candidates.to_dicts():reason_sets.setdefault((r['company_id'],r['reference_date']),set()).update(r['reasons'])
    for scenario in ['conservative','sensitivity']:
        f=pl.read_parquet(root/f'fundamentals_{scenario}.parquet')
        wide=f.select('company_id','reference_date','variable','value').pivot(on='variable',index=['company_id','reference_date'],values='value')
        joined=wide.join(metrics,on=['company_id','reference_date'],how='left')
        for label,variables in combinations.items():
            fund=joined.filter(pl.all_horizontal([pl.col(v).is_not_null() for v in variables]))
            for threshold in [None,*cfg['presence_scenarios']]:
                subset=fund if threshold is None else fund.filter(pl.col('instrument_id').is_not_null() & (pl.col('presence')>=threshold))
                rows.append(dict(accounting_scenario=scenario,combination=label,minimum_presence=threshold,
                    observations=subset.height,companies=subset['company_id'].n_unique(),
                    fundamentals_available=fund.height,liquidity_calculable=fund.filter(pl.col('calculable_candidates')>0).height,
                    representative_available=fund.filter(pl.col('instrument_id').is_not_null()).height))
            if label in cfg['joint_sets']:
                for o in joined.to_dicts():
                    reasons=reason_sets.get((o['company_id'],o['reference_date']),set())
                    if any(o[v] is None for v in variables):loss='fundamentals_missing'
                    elif not o.get('knowledge_date'):loss='receipt_unavailable'
                    elif o.get('instrument_id'):loss='jointly_available_before_liquidity_filter'
                    elif 'calendar_or_source_window_incomplete' in reasons:loss='prior_calendar_source_window_incomplete'
                    elif 'missing_source_or_ambiguous_daily_records' in reasons:loss='price_coverage_or_grain'
                    elif 'partial_known_instrument_history' in reasons:loss='prior_instrument_history_incomplete'
                    else:loss='no_valid_instrument_at_cutoff'
                    loss_rows.append(dict(accounting_scenario=scenario,combination=label,company_id=o['company_id'],reference_date=o['reference_date'],stage=loss,
                        passes_50=bool(o.get('instrument_id') and o.get('presence') is not None and o['presence']>=.5),
                        passes_80=bool(o.get('instrument_id') and o.get('presence') is not None and o['presence']>=.8),
                        passes_95=bool(o.get('instrument_id') and o.get('presence') is not None and o['presence']>=.95)))
        table(root,'joint_observations_'+scenario,joined)
    table(root,'joint_coverage',pl.DataFrame(rows,infer_schema_length=None),True)
    losses=pl.DataFrame(loss_rows);table(root,'observation_availability_stages',losses)
    table(root,'availability_losses',losses.group_by('accounting_scenario','combination','stage').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies')),True)


def main():
    p=argparse.ArgumentParser();p.add_argument('config');p.add_argument('--stage',choices=['calendar','liquidity','accounting','joint','all'],default='all');a=p.parse_args()
    cfg=json.loads(Path(a.config).read_text(encoding='utf8'));Path(cfg['output']).mkdir(parents=True,exist_ok=True)
    for stage,fn in [('calendar',calendar_stage),('liquidity',liquidity_stage),('accounting',accounting_stage),('joint',joint_stage)]:
        if a.stage in ('all',stage):fn(cfg)


if __name__=='__main__':main()
