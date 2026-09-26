"""Baseline cause memberships: overlapping, exclusive and exact intersections."""
from pathlib import Path
import json,itertools
import polars as pl
root=Path('data/research/round10')
base=pl.read_parquet('data/research/round9/analytics/full_fundamentals.parquet').select('company_id','reference_date','observation_document','variable','value','reasons')
dictionary=json.loads((root/'indicator_dictionary_v1.json').read_text(encoding='utf8'))
members=pl.DataFrame(dictionary['semantic_mappings']).select('company_id','consolidated',pl.col('statement').alias('statement_type'),pl.col('code').alias('account_code'),pl.col('description').alias('account_name'),'concept','start','end')
source=pl.read_parquet(root/'analytics/candidate_accounts.parquet')
present=source.join(members,on=['company_id','consolidated','statement_type','account_code','account_name']).filter((pl.col('end_date')>=pl.col('start'))&(pl.col('end_date')<=pl.col('end')))
evidence={(r['company_id'],r['document_key'],r['end_date'],r['concept']) for r in present.select('company_id','document_key','end_date','concept').unique().to_dicts()}
absence_path=root/'baseline_source_absence.csv'
source_absence=set(pl.read_csv(absence_path).select('company_id','reference_date','variable').iter_rows()) if absence_path.exists() else set()
rows=[]
for r in base.filter(pl.col('value').is_null()).to_dicts():
    causes=set();details=r['reasons']
    for reason in details:
        if reason=='missing_or_restricted_component':continue
        if reason.startswith('mapping_or_source_unavailable:capex'):
            concept=reason.split(':',1)[1]
            causes.add('account_present_unmapped' if (r['company_id'],r['observation_document'],r['reference_date'],concept) in evidence else 'component_not_located_or_mapping_unreviewed')
        elif reason.startswith('mapping_or_source_unavailable:lease_'):
            causes.add('lease_variant_undetermined')
        elif reason.startswith('mapping_or_source_unavailable:'):causes.add('component_not_located_or_mapping_unreviewed')
        elif reason in ('DVA_DFC_DDA_scope_not_corroborated','DVA_DRE_scope_not_verified_discontinued_operations'):causes.add('additional_confirmation_required_or_real_scope_divergence')
        elif reason in ('incompatible_account_regime_currency_scale_or_method','account_definition_not_verified'):causes.add('code_description_or_economic_scope_change')
        elif 'conflict' in reason or 'disagree' in reason or 'ambiguous' in reason:causes.add('value_or_definition_conflict')
        elif 'period' in reason or 'receipt' in reason or 'document' in reason:causes.add('period_or_version_unavailable_at_cutoff')
        elif 'break' in reason or 'restricted_cash' in reason:causes.add('preventive_configuration_or_cash_scope')
        elif 'denominator' in reason or 'tax_rate' in reason or 'capital' in reason:causes.add('inadequate_denominator_or_tax_rate')
        elif 'operating_tax' in reason:causes.add('operating_tax_not_attributed')
        else:causes.add('other_explicit_quality_restriction')
    if not causes:causes.add('dependent_component_unavailable')
    if (r['company_id'],r['reference_date'],r['variable']) in source_absence:
        causes.add('required_consolidated_statement_absent_in_stored_original_document')
    rows.append(dict(company_id=r['company_id'],reference_date=r['reference_date'],variable=r['variable'],causes=sorted(causes),
        combination='|'.join(sorted(causes)),exclusive=len(causes)==1,original_reasons=details))
frame=pl.DataFrame(rows);frame.write_parquet(root/'baseline_cause_membership.parquet',compression='zstd')
frame.group_by('variable','combination').len().sort('variable','len',descending=[False,True]).write_csv(root/'baseline_exclusive_combinations.csv')
frame.explode('causes',empty_as_null=True).group_by('variable','causes').agg(pl.len().alias('overlapping_observations'),pl.col('exclusive').sum().alias('exclusive_observations')).sort('variable','overlapping_observations',descending=[False,True]).write_csv(root/'baseline_causes.csv')
pairs=[]
for r in rows:
    for a,b in itertools.combinations(r['causes'],2):pairs.append(dict(variable=r['variable'],cause_a=a,cause_b=b))
pl.DataFrame(pairs).group_by('variable','cause_a','cause_b').len().sort('variable','len',descending=[False,True]).write_csv(root/'baseline_overlap_pairs.csv')
metrics=['ebitda','ebitda_margin','net_debt_ebitda','capex','fcf','roic','roic_proxy']
summary=frame.filter(pl.col('variable').is_in(metrics)).group_by('variable').agg(pl.len().alias('unavailable_distinct'),pl.col('exclusive').sum().alias('one_cause'),(~pl.col('exclusive')).sum().alias('overlapping_causes')).sort('variable')
summary.write_csv(root/'baseline_unavailability.csv')
(root/'diagnosis_limits.json').write_text(json.dumps(dict(source_presence_test='Exact company, pinned document, end date and validated semantic mapping; no future values',
    no_false_absence_claim='Unlocated component and unreviewed mapping remain one unresolved class until documentary evidence distinguishes them',
    no_double_count='Cause membership overlaps; exact combinations partition unavailable observations; do not sum marginal cause totals',
    aggregate_capex='Round9 already accepted approved explicit combined total; no new rule claims credit for this existing behavior'),indent=2),encoding='utf8')
print(summary.to_dicts())
keys=['company_id','reference_date']
a=base.filter(pl.col('variable')=='net_debt_without_leases').select(*keys,pl.col('value').alias('without'))
b=base.filter(pl.col('variable')=='net_debt_with_leases').select(*keys,pl.col('value').alias('with'),'reasons')
variants=a.join(b,on=keys);lost=variants.filter(pl.col('without').is_not_null()&pl.col('with').is_null())
lost.write_parquet(root/'debt_variant_lost_positions.parquet')
lost.explode('reasons',empty_as_null=True).group_by('reasons').len().sort('len',descending=True).write_csv(root/'debt_variant_loss_reasons.csv')
