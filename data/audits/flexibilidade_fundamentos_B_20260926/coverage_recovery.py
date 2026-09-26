from pathlib import Path
import json
import polars as pl
O=Path(__file__).parent;P=O.parent/'recuperacao_cobertura_B_20260926';KEY=['company_id','reference_date']
CONCEPTS=['revenue','ebit','net_income_total','net_income_owners','cfo','dda_income','capex','fcf','ebitda']
def walk(n):
    if isinstance(n,dict):
        yield n
        for v in n.values():yield from walk(v)
    elif isinstance(n,list):
        for v in n:yield from walk(v)
def main():
    old=pl.read_parquet(P/'painel_fundamentos.parquet');new=pl.read_parquet(O/'painel_fundamentos.parquet')
    rows=[];summary=[]
    variables=[c+'_'+w for c in CONCEPTS for w in ['quarter','ttm'] if c+'_'+w in old.columns]
    for (company,),frame in old.sort(KEY).group_by('company_id',maintain_order=True):
        for v in variables:
            dates=frame['reference_date'].to_list();values=frame[v].to_list();valid=[i for i,x in enumerate(values) if x is not None]
            if not valid:continue
            for i in range(valid[0]+1,valid[-1]):
                if values[i] is None:
                    rows.append({'company_id':company,'reference_date':dates[i],'variable':v,
                      'gap_kind':'sandwich_immediate' if values[i-1] is not None and values[i+1] is not None else 'internal_sequence',
                      'preceding_observed':max(dates[j] for j in valid if j<i),'following_observed':min(dates[j] for j in valid if j>i)})
    gaps=pl.DataFrame(rows).join(new.unpivot(on=variables,index=KEY,variable_name='variable',value_name='new_value'),on=KEY+['variable'],validate='1:1')
    gaps=gaps.with_columns(pl.col('new_value').is_not_null().alias('recovered'));gaps.write_parquet(O/'sandwich_gap_resolution.parquet')
    gaps.group_by('variable','gap_kind').agg(pl.len().alias('before'),pl.col('recovered').sum(),pl.col('company_id').filter(pl.col('recovered')).n_unique().alias('companies_recovered')).write_csv(O/'sandwich_summary.csv')
    blocked=pl.read_parquet(O/'four_panel_quarters_missing_ttm.parquet').select(KEY+['variable']).unique()
    blocked=blocked.join(new.unpivot(on=blocked['variable'].unique().to_list(),index=KEY,variable_name='variable',value_name='new_value'),on=KEY+['variable'],validate='1:1')
    blocked.write_parquet(O/'ttm_four_operands_resolution.parquet')
    blocked.group_by('variable').agg(pl.len().alias('before'),pl.col('new_value').count().alias('recovered')).write_csv(O/'ttm_four_operands_summary.csv')
    failures=[];remaining=[]
    for receipt in [{'path':str(p),'company_id':p.stem} for p in sorted((O/'regenerated_v4/integration_partitions').glob('*.parquet'))]:
        f=pl.scan_parquet(receipt['path']).filter(pl.col('variable').is_in([c+'_ttm' for c in CONCEPTS])&pl.col('value').is_null()).select(KEY+['variable','reasons','calculation_json']).collect()
        for r in f.iter_rows(named=True):
            for node in walk(json.loads(r['calculation_json'])):
                route=node.get('quarter_sum_route')
                if not route:continue
                calc=route.get('calculation',{});parts=calc.get('operand_status',[]);basis=calc.get('accounting_basis',{})
                if len(parts)==4 and all(c.get('value') is not None and not c.get('reasons') for c in parts) and route.get('value') is None:
                    record={k:r[k] for k in KEY+['variable']}|{'route_reasons':json.dumps(route.get('reasons')),'basis_status':basis.get('status'),
                        'specific_block':basis.get('continuity_not_applied'),'basis_compatibility':basis.get('compatibility'),'evidence':json.dumps(basis,ensure_ascii=False)}
                    remaining.append(record)
                    specific=basis.get('continuity_not_applied')
                    documented_block=specific in {'material_comparative_revision_exceeds_threshold','operand_period_restated','restricted_overlapping_context','scoped_issue_cannot_be_bypassed_by_alternative_route'} or basis.get('status')=='conflicting_overlapping_periods'
                    if not route.get('reasons') or not documented_block:failures.append(record)
    pl.DataFrame(remaining,infer_schema_length=None).write_parquet(O/'remaining_four_quarter_blocks.parquet')
    (O/'completeness_checks.json').write_text(json.dumps({'unexplained_four_quarter_processing_failures':len(failures),
        'old_blocked_cells':blocked.height,'old_blocked_cells_recovered':blocked['new_value'].count(),
        'internal_gaps_before':gaps.height,'internal_gaps_recovered':int(gaps['recovered'].sum()),
        'limit':'Quarter availability at earlier observation cutoffs is not sufficient; source-route operand census uses one current cutoff. Counts per field include dependent fields, reported separately by variable.'},indent=2),encoding='utf8')
    pl.DataFrame(failures,infer_schema_length=None).write_parquet(O/'unexplained_four_quarter_blocks.parquet')
    assert not failures, 'Review unexplained route blocks; do not promote automatically'
    print('Continuity and common-cutoff route checks completed',flush=True)
if __name__=='__main__':main()
