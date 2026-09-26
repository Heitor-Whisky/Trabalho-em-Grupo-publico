"""Evidence and plausibility diagnostics; no filtering or value changes."""
from pathlib import Path
from statistics import median
from decimal import Decimal
import json
import polars as pl
from marketdata.analytics.knowledge_quarters import quarter_end
O=Path(__file__).parent;K=['company_id','reference_date'];P=O.parent/'recuperacao_cobertura_B_20260926'

def walk(node):
    if isinstance(node,dict):
        yield node
        for value in node.values():yield from walk(value)
    elif isinstance(node,list):
        for value in node:yield from walk(value)

def main():
    f=pl.read_parquet(O/'painel_fundamentos.parquet')
    # Only prior observations already known at the current cutoff participate.
    # Continuous diagnostics, not a fabricated stability criterion for approval.
    history=[]
    for (company,),frame in f.sort(K).group_by('company_id',maintain_order=True):
        records=frame.to_dicts()
        for r in records:
            value=r['dda_estimated_ttm']
            if value is None:continue
            previous=[p for p in records if p['reference_date']<r['reference_date'] and
                      p['knowledge_date']<=r['knowledge_date'] and p['dda_estimated_ttm'] is not None][-8:]
            ref=median([abs(p['dda_estimated_ttm']) for p in previous]) if previous else None
            history.append({k:r[k] for k in K+['knowledge_date','name','dda_estimated_ttm','ebit_ttm','ebitda_estimated_ttm','ebitda_ttm']}|
                {'previous_observations':len(previous),'previous_median_abs_DDA':ref,
                 'DDA_to_previous_median':value/ref if ref else None,
                 'diagnostic_only':'Não valida abrangência nem exclui valores; mediana de até oito observações anteriores conhecidas no corte.'})
    pl.DataFrame(history).write_parquet(O/'estimated_historical_diagnostic.parquet',compression='zstd')
    # Basis comparisons can be repeated through dependent lineage; deduplicate
    # by source IDs, cutoff, magnitude and policy, not by numerical value alone.
    comparisons={};estimate_rows=[]
    for path in sorted((O/'regenerated_v4/integration_partitions').glob('*.parquet')):
        part=pl.scan_parquet(path).filter(pl.col('variable').is_in([
            'revenue_quarter','revenue_ttm','ebit_quarter','ebit_ttm',
            'net_income_total_quarter','net_income_total_ttm','cfo_ttm',
            'dda_income_ttm','dda_estimated_ttm','capex_ttm'])).select(K+['variable','value','knowledge_date','calculation_json','evidence_class','hypothesis_dependent','canonical_components']).collect()
        for r in part.iter_rows(named=True):
            root=json.loads(r['calculation_json'])
            for n in walk(root):
                reason=n.get('reason') or n.get('precision_reason','')
                if str(reason).startswith('research_source_scale_allowance:') and 'difference' in n:
                    bound=n.get('tolerance',n.get('bound'))
                    if bound is None:continue
                    exact_sources=n.get('origins') or n.get('precision_sources') or n.get('sources')
                    sources=exact_sources or r['canonical_components']
                    token=json.dumps([r['company_id'],r['knowledge_date'],sources,
                        None if exact_sources else [r['reference_date'],r['variable']],n['difference'],bound],sort_keys=True)
                    record={k:r[k] for k in K+['variable','knowledge_date']}|{
                        'difference':float(n['difference']),'tolerance':float(bound),
                        'accepted':abs(Decimal(n['difference']))<=Decimal(bound),
                        'reason':reason,'sources':json.dumps(sources),'exact_comparison_sources':bool(exact_sources),
                        'result_available':r['value'] is not None}
                    comparisons.setdefault(token,record)
            if r['variable']=='dda_estimated_ttm' and r['value'] is not None:
                found=[n['estimation_assumption'] for n in walk(root) if 'estimation_assumption' in n]
                estimate_rows.append({k:r[k] for k in K+['value','knowledge_date','evidence_class','hypothesis_dependent']}|
                    {'scope_validated':all(x.get('validated_result_scope',False) for x in found) if found else False,
                     'selected_sources':json.dumps(sorted({x.get('source','') for x in found})),
                     'scope_records':json.dumps(found,ensure_ascii=False)})
    pl.DataFrame(list(comparisons.values()),infer_schema_length=None).write_parquet(O/'scale_comparison_diagnostics.parquet',compression='zstd')
    pl.DataFrame(estimate_rows,infer_schema_length=None).write_parquet(O/'estimated_scope_diagnostics.parquet',compression='zstd')
    sequence=f.select(K+['knowledge_date','ebitda_estimated_quarter','ebitda_estimated_ttm']).rename({'ebitda_estimated_quarter':'quarter_0'})
    for lag in [1,2,3]:
        sequence=sequence.with_columns(pl.col('reference_date').map_elements(lambda d:quarter_end(d,-lag),return_dtype=pl.String).alias('wanted'))
        sequence=sequence.join(f.select('company_id',pl.col('reference_date').alias('wanted'),pl.col('ebitda_estimated_quarter').alias('quarter_'+str(lag))),on=['company_id','wanted'],how='left',validate='m:1').drop('wanted')
    sequence=sequence.filter(pl.col('ebitda_estimated_ttm').is_null()&pl.all_horizontal(pl.col('quarter_'+str(i)).is_not_null() for i in range(4)))
    reasons=pl.scan_parquet(O/'regenerated_v4/analytical_long.parquet').filter(pl.col('variable')=='ebitda_estimated_ttm').select(K+['reasons','formula']).collect()
    sequence.join(reasons,on=K,validate='1:1').write_parquet(O/'estimated_four_panel_quarters_without_TTM.parquet')
    print('Comparisons',len(comparisons),'DDA estimates',len(estimate_rows),flush=True)
if __name__=='__main__':main()
