"""Local, isolated before/after verification of comparative-audit fixes."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, sys
import polars as pl

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
AUDIT=REPO/'data/audits/comparacao_publica_20260917'

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def run(output, phase):
    from marketdata.analytics.statements import select_periods
    output.mkdir(parents=True,exist_ok=True)
    if phase=='before':
        if (output/'before.json').exists():raise ValueError('Baseline already exists; choose a new output directory')
        baseline=json.loads((AUDIT/'local_before.json').read_text(encoding='utf8'))['files']
        frozen={str(p.relative_to(REPO)):sha(p) for p in AUDIT.iterdir() if p.is_file()}
        for name in baseline:
            p=REPO/name
            if p.is_file():frozen[name]=sha(p)
        for item in json.loads((AUDIT/'sample_inputs.json').read_text()):frozen[item['original']]=sha(REPO/item['original'])
        for folder in ['marketdata','ui','tests','docs','config']:
            for p in (REPO/folder).rglob('*'):
                if p.is_file() and '__pycache__' not in p.parts:
                    rel=p.relative_to(REPO);frozen[str(rel)]=sha(p)
                    target=output/'source_before'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
        (output/'before.json').write_text(json.dumps(frozen,indent=2),encoding='utf8')
        (output/'git_before.txt').write_text(subprocess.check_output(['git','status','--short'],cwd=REPO,text=True),encoding='utf8')
    sample=pl.read_parquet(AUDIT/'our_parser_rows.parquet')
    gpa=sample.filter(pl.col('company_id')=='BR_CVM_014826')
    history=pl.concat([pl.scan_parquet(REPO/f'data/research/round3/full/demonstracoes/{kind}_{year}.parquet')
        .filter(pl.col('company_id')=='BR_CVM_014826').collect() for kind in ['itr','dfp'] for year in [2021,2022,2023]],how='diagonal_relaxed')
    results=[]
    for case,frame,context in [('sample_12',sample,None),('GPA_limited',gpa,None),('GPA_full',history,None),('GPA_short_with_local_context',gpa,history)]:
        out=select_periods(frame,'quarterly',basis_history=context)
        out.write_parquet(output/f'{phase}_{case}.parquet')
        results.append({'case':case,'rows':out.height,'available':out['selected_value'].is_not_null().sum()})
    (output/f'{phase}_counts.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    if phase=='after':
        from comparative_impact import compare_statements
        comparisons=[]
        for item in results:
            case=item['case']
            a=pl.read_parquet(output/f'before_{case}.parquet');b=pl.read_parquet(output/f'after_{case}.parquet')
            comp=compare_statements(a,b)
            comp=comp.with_columns(pl.lit(case).alias('case'),
                pl.lit('Only derived cells and downstream TTM/growth/margins using these cells; reported accounts preserved').alias('dependency_scope'))
            comparisons.append(comp)
        combined=pl.concat(comparisons,how='diagonal_relaxed')
        combined.write_parquet(output/'impact_all.parquet');combined.filter(pl.col('changed')).write_csv(output/'impact_changed.csv')
        baseline=json.loads((output/'before.json').read_text(encoding='utf8'))
        modifications=[k for k,v in baseline.items() if not (REPO/k).exists() or sha(REPO/k)!=v]
        preserved_data=[k for k in baseline if k.replace('\\','/').startswith('data/') or k.endswith('.xlsx') or k.startswith('config')]
        assert not set(preserved_data)&set(modifications),'Protected inputs changed'
        (output/'preservation.json').write_text(json.dumps({'checked':len(baseline),'protected':len(preserved_data),'protected_changes':0,'changed_program_files':modifications},indent=2),encoding='utf8')
        (output/'git_after.txt').write_text(subprocess.check_output(['git','status','--short'],cwd=REPO,text=True),encoding='utf8')
    print(json.dumps(results))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--phase',choices=['before','after'],required=True)
    args=p.parse_args();run(args.output,args.phase)
