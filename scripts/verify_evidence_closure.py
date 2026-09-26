"""Compare values, selected evidence and retained alternatives against parent."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import polars as pl
from marketdata.services.analytical_export import export_bytes
K=['company_id','reference_date','variable']


def verify(parent,root):
    out=root/'comparison';out.mkdir(exist_ok=True)
    summaries=[];changes=[]
    cols=K+['value','value_decimal','evidence_class','calculation_route','hypothesis_dependent','canonical_components','reasons','status']
    for policy in ['A','B']:
        a=pl.read_parquet(parent/f'{policy}_release/analytical_long.parquet',columns=cols).sort(K)
        b=pl.read_parquet(root/f'{policy}_release/analytical_long.parquet',columns=cols).sort(K)
        assert a.select(K).equals(b.select(K)) and not b.select(K).is_duplicated().any()
        c=a.join(b,on=K,suffix='_new',validate='1:1')
        numeric=c.filter(~pl.col('value').eq_missing(pl.col('value_new')))
        assert numeric.is_empty(), 'Unexpected numerical/availability change requires investigation'
        diff=c.filter((pl.col('evidence_class')!=pl.col('evidence_class_new'))|
            (pl.col('calculation_route')!=pl.col('calculation_route_new'))|
            (~pl.col('canonical_components').eq_missing(pl.col('canonical_components_new'))))
        summaries.append({'policy':policy,'cells':c.height,'numeric_or_availability_changes':numeric.height,
            'evidence_changes':c.filter(pl.col('evidence_class')!=pl.col('evidence_class_new')).height,
            'route_changes':c.filter(pl.col('calculation_route')!=pl.col('calculation_route_new')).height,
            'component_changes':c.filter(~pl.col('canonical_components').eq_missing(pl.col('canonical_components_new'))).height})
        diff=diff.with_columns(pl.lit(policy).alias('policy'));changes.append(diff)
    all_changes=pl.concat(changes,how='diagonal_relaxed')
    all_changes.write_parquet(out/'before_after_cells.parquet')
    (out/'before_after_cells.csv').write_bytes(export_bytes(all_changes,'csv'))
    table=all_changes.filter(pl.col('evidence_class')!=pl.col('evidence_class_new')).select(*K,'value',
        pl.col('evidence_class').alias('evidence_before'),pl.col('evidence_class_new').alias('evidence_after'),
        pl.col('calculation_route').alias('route_before'),pl.col('calculation_route_new').alias('route_after'))
    table.write_parquet(out/'evidence_changes.parquet');table.write_csv(out/'evidence_changes.csv')
    table.group_by('company_id','variable').len().sort('company_id','variable').write_csv(out/'evidence_changes_summary.csv')
    old=pl.read_parquet(parent/'comparison/comparacao_celulas.parquet')
    expected=old.filter((pl.col('change')=='valor_preservado')&~pl.col('hypothesis_dependent')&pl.col('hypothesis_dependent_B')).select(K)
    actual=table.select(K)
    remaining=expected.join(actual,on=K,how='anti')
    assert remaining.is_empty(), remaining
    # Compare complete chosen lineage for changed cells. Same outputs do not
    # certify scope; the preserved runtime controls and catalog provide scope.
    audits=[]
    for company in table['company_id'].unique():
        oldf=pl.read_parquet(parent/'B_release/current/companies'/f'{company}.parquet')
        newf=pl.read_parquet(root/'B_release/current/companies'/f'{company}.parquet')
        for row in oldf.join(newf,on=K,suffix='_new',validate='1:1').iter_rows(named=True):
            if row['calculation_json']==row['calculation_json_new']:continue
            audits.append({k:row[k] for k in K}|{'before':json.loads(row['calculation_json']),
                'after':json.loads(row['calculation_json_new'])})
    (out/'lineage_changes.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2),encoding='utf8')
    result={'summary':summaries,'original_94_investigated':expected.height,'original_keys_remaining':remaining.height,
        'evidence_changed_keys':table.height,'no_numeric_or_availability_change':True,
        'unchanged_source_scope':'No new documentary approval; existing candidate controls and catalog preserved.'}
    (out/'closure_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();verify(a.parent,a.output)
