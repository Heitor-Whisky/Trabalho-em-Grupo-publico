"""Same signed invocation; require partition reuse and identical canonical values."""
from pathlib import Path
import json,subprocess,sys
import polars as pl
O=Path('data/audits/flexibilidade_fundamentos_B_20260926');R=O/'regenerated_v4'
def main():
    before=json.loads((R/'regeneration_manifest.json').read_text('utf8'))
    (O/'full_before_resume_manifest.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf8')
    a=pl.read_parquet(R/'analytical_wide.parquet').sort(['company_id','reference_date'])
    with (O/'full_resume.log').open('w',encoding='utf8') as f:
        result=subprocess.run([sys.executable,'-B','-X','utf8','-m','marketdata','regenerate-derived',str(O/'run.json')],stdout=f,stderr=subprocess.STDOUT)
    assert result.returncode==0,'See full_resume.log'
    after=json.loads((R/'regeneration_manifest.json').read_text('utf8'))
    b=pl.read_parquet(R/'analytical_wide.parquet').sort(['company_id','reference_date'])
    assert a.equals(b) and a.schema==b.schema
    assert before['run_id']==after['run_id']
    assert all(s['reused']==277 and s['recomputed']==0 for s in after['stages']),after['stages']
    keys=['company_id','reference_date','variable']
    unique=pl.scan_parquet(R/'analytical_long.parquet').select(keys).collect()
    assert not unique.is_duplicated().any()
    report={'observations':b.height,'companies':b['company_id'].n_unique(),'variables':unique['variable'].n_unique(),'wide_non_key_columns':b.width-2,
            'identical_values_types_and_nulls':True,'unique_long_keys':True,'reused_partitions':831,'recomputed_partitions':0,
            'run_id_preserved':True,'stages':after['stages']}
    (O/'full_resume_validation.json').write_text(json.dumps(report,indent=2),'utf8');print(report,flush=True)
if __name__=='__main__':main()
