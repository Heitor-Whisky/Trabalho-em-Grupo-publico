"""Differences, one-factor gains, validated legacy integration and concentration."""
from pathlib import Path
from decimal import Decimal
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.analytical_export import integrate_analytical
from marketdata.services.quarterly_research import dump

root=Path('data/research/round10');keys=['company_id','reference_date'];key=keys+['variable']
columns=key+['value','value_decimal','reasons','knowledge_date','observation_document','status']
new=pl.read_parquet(root/'analytics/full_fundamentals.parquet',columns=columns)
old=pl.read_parquet('data/research/round9/analytics/full_fundamentals.parquet',columns=columns)
assert new.select(key).is_duplicated().sum()==0
oldlookup={(r['company_id'],r['reference_date'],r['variable']):r for r in old.to_dicts()}
changes=[]
for r in new.to_dicts():
    before=oldlookup.get(tuple(r[k] for k in key));a=Decimal(before['value_decimal']) if before and before['value_decimal'] is not None else None
    b=Decimal(r['value_decimal']) if r['value_decimal'] is not None else None
    if not before:status='new_variant_available' if b is not None else 'new_variant_unavailable'
    elif a is None and b is not None:status='newly_available'
    elif a is not None and b is None:status='removed'
    elif a is None and b is None:status='still_unavailable'
    elif a==b:status='unchanged'
    else:status='changed'
    explanation='explicit_uniform_financial_debt_definition_change' if r['variable']=='net_debt_ebitda' else 'validated_semantics_or_source_scope_checks'
    if r['variable'] in ['roic','roic_proxy']:
        assert before and status in ('unchanged','still_unavailable') and before['reasons']==r['reasons']
        explanation='immutable_round9_definition_and_values'
    changes.append({k:r[k] for k in key}|dict(status=status,old_value_decimal=before['value_decimal'] if before else None,new_value_decimal=r['value_decimal'],
        old_reasons=before['reasons'] if before else [],new_reasons=r['reasons'],explanation=explanation))
diff=pl.DataFrame(changes);diff.write_parquet(root/'comparison_round9.parquet',compression='zstd')
diff.filter(pl.col('status').is_in(['removed','changed'])).with_columns(pl.col('old_reasons').list.join(';'),pl.col('new_reasons').list.join(';')).write_csv(root/'retired_observations.csv')
for dims,label in [(['variable','status'],'variable'),(['variable','year','status'],'year'),(['company_id','variable','status'],'company')]:
    diff.with_columns(pl.col('reference_date').str.slice(0,4).alias('year')).group_by(dims).len().sort(dims).write_csv(root/f'comparison_{label}.csv')
summary=new.group_by('variable').agg(pl.col('value').count().alias('observations_available'),pl.col('company_id').filter(pl.col('value').is_not_null()).n_unique().alias('companies_available')).sort('variable')
summary.write_csv(root/'coverage_indicators.csv')
gains=[]
target=['ebitda','ebitda_margin','net_debt_ebitda','capex','fcf','roic','roic_proxy','roic_research']
for scenario in ['semantic_only','dda_only','debt_only']:
    path=root/('ablation_'+scenario)/'full_fundamentals.parquet'
    if not path.exists():continue
    stage=pl.read_parquet(path,columns=key+['value']).filter(pl.col('variable').is_in(target)).join(old.select(*key,pl.col('value').alias('baseline')),on=key,how='left')
    for variable in target:
        if variable=='roic_research':continue  # New convention in every scenario, not a causal gain of this switch.
        x=stage.filter(pl.col('variable')==variable)
        if not x.height:continue
        gains.append(dict(scenario=scenario,variable=variable,baseline_available=x['baseline'].count(),available=x['value'].count(),
            newly_available=x.filter(pl.col('baseline').is_null()&pl.col('value').is_not_null()).height,
            removed=x.filter(pl.col('baseline').is_not_null()&pl.col('value').is_null()).height,
            changed=x.filter(pl.col('baseline').is_not_null()&pl.col('value').is_not_null()&(pl.col('baseline')!=pl.col('value'))).height,
            interpretation='Explicit variant change, not proof of complete leases' if scenario=='debt_only' else 'Other feature switches held at round9 behavior'))
if gains:pl.DataFrame(gains).write_csv(root/'isolated_correction_gains.csv')
integration=integrate_analytical(root/'analytics/full_fundamentals.parquet',{'round7':'data/research/round7/fundamentals_conservative.parquet'},root/'analytical_long.parquet',root/'analytical_wide.parquet')
dump(root/'integration_validation.json',integration)
wide=pl.read_parquet(root/'analytical_wide.parquet')
selections=pl.read_parquet('data/research/round9/representative_instruments.parquet')
candidates=pl.read_parquet('data/research/round9/liquidity_candidates.parquet')
selection=selections.join(candidates.select(*keys,'instrument_id','presence','calculable','full_history','coverage_fraction'),on=keys+['instrument_id'],how='left')
assert selection.select(keys).is_duplicated().sum()==0
joined=wide.join(selection,on=keys,how='left');joined.write_parquet(root/'analytical_with_liquidity.parquet',compression='zstd')
sets={'six_research_diagnostic':['roic_research','ebitda','ebitda_margin','net_debt_ebitda_identified','capex','fcf'],
      'ROIC_research_and_margin':['roic_research','ebitda_margin'],'margin_and_identified_leverage':['ebitda_margin','net_debt_ebitda_identified'],
      'Capex_and_FCF':['capex','fcf'],'previous_set_A':['ebit_margin_ttm','revenue_ttm_yoy','roa_ttm'],
      'previous_set_B':['net_margin_ttm','revenue_ttm_yoy','asset_turnover_ttm']}
joint=[]
for label,variables in {**sets,**{v:[v] for v in target}}.items():
    available=joined.filter(pl.all_horizontal(pl.col(v).is_not_null() for v in variables))
    for threshold in [None,0,.5,.8,.95]:
        group=available if threshold is None else available.filter(pl.col('instrument_id').is_not_null()&pl.col('calculable').fill_null(False)&pl.col('full_history').fill_null(False)&(pl.col('presence')>=threshold))
        joint.append(dict(set=label,variables=';'.join(variables),minimum_presence=threshold,observations=group.height,companies=group['company_id'].n_unique()))
pl.DataFrame(joint).write_csv(root/'joint_coverage_liquidity.csv')
# Distribution is descriptive; never a new eligibility threshold.
profiles=[]
for variable in target:
    frame=new.filter((pl.col('variable')==variable)&pl.col('value').is_not_null())
    for company,rows in frame.group_by('company_id'):
        dates=sorted(rows['reference_date']);indices=[int(d[:4])*4+(int(d[5:7])-1)//3 for d in dates]
        longest=run=0;prev=None
        for i in indices:run=run+1 if prev is not None and i==prev+1 else 1;longest=max(longest,run);prev=i
        profiles.append(dict(variable=variable,company_id=company[0],observations=len(dates),years=len({d[:4] for d in dates}),first=dates[0],last=dates[-1],
            quarters_in_span=indices[-1]-indices[0]+1,gaps_in_span=indices[-1]-indices[0]+1-len(indices),longest_consecutive_quarters=longest))
profile=pl.DataFrame(profiles);profile.write_csv(root/'history_by_company.csv')
concentration=[]
for variable in target:
    p=profile.filter(pl.col('variable')==variable)
    concentration.append(dict(variable=variable,companies=p.height,observations=int(p['observations'].sum()),
        median_observations=p['observations'].median(),median_distinct_years=p['years'].median(),companies_under_4_observations=p.filter(pl.col('observations')<4).height,
        top10_share=(p.sort('observations',descending=True).head(10)['observations'].sum()/p['observations'].sum()) if p.height else None))
pl.DataFrame(concentration).write_csv(root/'concentration_summary.csv')
new.filter(pl.col('variable').is_in(target)).with_columns(pl.col('reference_date').str.slice(0,4).alias('year')).group_by('variable','year').agg(pl.col('value').count().alias('observations'),pl.col('company_id').filter(pl.col('value').is_not_null()).n_unique().alias('companies')).sort('variable','year').write_csv(root/'coverage_year.csv')
new.filter(pl.col('value').is_null()).explode('reasons',empty_as_null=True).group_by('variable','reasons').len().sort('variable','len',descending=[False,True]).write_csv(root/'remaining_restrictions.csv')
members=pl.read_csv(root/'semantic_mappings.csv')
sources=pl.scan_parquet(root/'analytics/candidate_accounts.parquet').join(members.lazy(),left_on=['company_id','consolidated','statement_type','account_code','account_name'],right_on=['company_id','consolidated','statement','code','description']).filter((pl.col('end_date')>=pl.col('start'))&(pl.col('end_date')<=pl.col('end')))
sources.sink_parquet(root/'mapping_evidence.parquet',compression='zstd')
matched=pl.read_parquet(root/'mapping_evidence.parquet',columns=['mapping_id']).unique()
members.join(matched,on='mapping_id',how='anti').write_csv(root/'mappings_without_matching_consolidated_rows.csv')
dump(root/'coverage_summary.json',dict(companies=wide['company_id'].n_unique(),observations=wide.height,indicator_coverage=summary.to_dicts(),
    concentration=concentration,joint=joint,integrated_variables=integration['variables'],completed_isolated_scenarios=sorted({g['scenario'] for g in gains})))
print(json.dumps(dict(indicator_rows=new.height,integrated_rows=integration['rows'],observations=wide.height,completed_ablations=len({g['scenario'] for g in gains}))))
