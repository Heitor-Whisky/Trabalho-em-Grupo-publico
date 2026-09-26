"""Reprocess analytical partitions from frozen local caches; never fetch sources."""
from pathlib import Path
import argparse,json,hashlib,time
import polars as pl
from marketdata.services.quarterly_research import QuarterlyResearch,dump,save_table
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.services.research_conventions import ResearchConventions
from marketdata.services.analytical_export import integrate_analytical
from marketdata.utils.files import compute_file_sha256

DEFAULT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2')

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=DEFAULT);parser.add_argument('--companies',nargs='+');parser.add_argument('--baseline',type=Path);parser.add_argument('--account-controls',type=Path);parser.add_argument('--previous-controls',type=Path);parser.add_argument('--recheck-mixed-scale-ratios',action='store_true');args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    frozen=args.baseline or Path('data/exports/mestrado_20260916_200025/painel_integrado_v1')
    selected=pl.read_parquet(frozen/'empresas_277.parquet')['company_id'].to_list()
    if args.companies:
        assert set(args.companies)<=set(selected);selected=args.companies
    documents_path=Path('data/research/round6/documents.parquet');docs=pl.read_parquet(documents_path).partition_by('company_id',as_dict=True)
    inputs={str(documents_path):compute_file_sha256(documents_path)}
    for f in frozen.glob('*.parquet'):inputs[str(f)]=compute_file_sha256(f)
    code={str(p):compute_file_sha256(p) for p in [Path(__file__),*Path('marketdata/analytics').glob('*.py'),*Path('marketdata/services').glob('*research*.py'),Path('marketdata/services/research_conventions.py')]}
    stages=[('basic',QuarterlyResearch,Path('data/research/round6/research_config_v1.json'),Path('data/research/round6/candidate_accounts.parquet'),Path('data/research/round7/fundamentals_conservative.parquet')),
            ('legacy',AdvancedResearch,Path('data/research/round9/research_config_v1.json'),Path('data/research/round9/analytics/candidate_accounts.parquet'),Path('data/research/round9/analytics/full_fundamentals.parquet')),
            ('current',ResearchConventions,Path('data/research/round10/research_config_v1.json'),Path('data/research/round10/analytics/candidate_accounts.parquet'),Path('data/research/round10/analytics/full_fundamentals.parquet'))]
    summaries=[]
    for name,cls,config,cache,oldpath in stages:
        if args.baseline:oldpath=args.baseline/name/'full_fundamentals.parquet'
        cfg=json.loads(config.read_text(encoding='utf8'));cfg['output']=str(out/name)
        if args.account_controls:
            cfg['account_controls']=str(args.account_controls)
            inputs[str(args.account_controls)]=compute_file_sha256(args.account_controls)
        if name=='current':cfg['preserve_from']=str(out/'legacy/full_fundamentals.parquet')
        for f in [config,cache,oldpath,Path(cfg['dictionary']),Path(cfg['accounting_breaks'])]:inputs[str(f)]=compute_file_sha256(f)
        dump(out/(name+'_config.json'),cfg);service=cls(out/(name+'_config.json'))
        accounts=pl.read_parquet(cache);original=pl.read_parquet(oldpath)
        # Only companies with a changed exact-period flow value can hit the
        # new check. Superset includes custom-account semantic changes.
        changed=accounts.filter(pl.col('start_date').is_not_null()&pl.col('analytic_value').is_not_null()).group_by('company_id','statement_type','account_code','consolidated','start_date','end_date','currency','scale').agg(pl.col('analytic_value').n_unique().alias('values')).filter(pl.col('values')>1)['company_id'].unique().to_list()
        semantic=service.dictionary.get('semantic_mappings',[])
        changed=set(changed)|{m['company_id'] for m in semantic if m['company_id']!='*'}
        if any(m['company_id']=='*' for m in semantic):changed=set(selected)
        if args.account_controls:
            controls=pl.read_parquet(args.account_controls,columns=['canonical_id','treatment_timeline'])
            ids=controls['canonical_id']
            if args.previous_controls:
                previous=pl.read_parquet(args.previous_controls,columns=['canonical_id','treatment_timeline'])
                inputs[str(args.previous_controls)]=compute_file_sha256(args.previous_controls)
                delta=controls.join(previous,on='canonical_id',how='full',coalesce=True,suffix='_before').filter(~pl.col('treatment_timeline').eq_missing(pl.col('treatment_timeline_before')))
                ids=delta['canonical_id']
            changed=set(accounts.filter(pl.col('canonical_id').is_in(ids.implode()))['company_id'].unique())
        if args.recheck_mixed_scale_ratios:
            changed|=set(accounts.group_by('company_id').agg(pl.col('scale').n_unique().alias('scales')).filter(pl.col('scales')>1)['company_id'])
        if name=='current':changed |= set(summaries[-1]['recomputed_company_ids'])
        accts=accounts.partition_by('company_id',as_dict=True);old=original.partition_by('company_id',as_dict=True)
        signature=hashlib.sha256(json.dumps(dict(code=code,controls_code=compute_file_sha256(Path('marketdata/services/accounting_controls.py')),controls_hash=compute_file_sha256(args.account_controls) if args.account_controls else None,previous_controls_hash=compute_file_sha256(args.previous_controls) if args.previous_controls else None,recheck_mixed_scale_ratios=args.recheck_mixed_scale_ratios,config=cfg,cache=compute_file_sha256(cache),old=compute_file_sha256(oldpath),documents=inputs[str(documents_path)]),sort_keys=True).encode()).hexdigest()
        checkpoints=out/name/'checkpoints.json';state=json.loads(checkpoints.read_text()) if checkpoints.exists() else {}
        reused=0;recomputed=[]
        for n,company in enumerate(selected,1):
            dest=out/name/'companies'/(company+'.parquet');st=state.get(company,{})
            if dest.exists() and st.get('signature')==signature and st.get('hash')==compute_file_sha256(dest):reused+=1;continue
            if company not in changed:
                result=old[(company,)]
            else:
                rows=accts.get((company,),pl.DataFrame()).to_dicts();dd=docs[(company,)].to_dicts();result=[]
                for obs in service.observations(dd):result.extend(service.transform(rows,dd,obs))
                result=pl.DataFrame(result,infer_schema_length=None);recomputed.append(company)
            save_table(dest,result);state[company]=dict(signature=signature,hash=compute_file_sha256(dest),recomputed=company in changed);dump(checkpoints,state)
            if n%15==0 or company=='BR_CVM_014826':print(name,n,len(selected),company,flush=True)
        result=pl.concat([pl.read_parquet(out/name/'companies'/(c+'.parquet')) for c in selected],how='diagonal_relaxed')
        save_table(out/name/'full_fundamentals.parquet',result)
        summaries.append(dict(stage=name,rows=result.height,recomputed_company_ids=sorted(changed&set(selected)),untouched_company_ids=sorted(set(selected)-changed),checkpoint_reused=reused))
        del accts,accounts,old,original,result
    integration=integrate_analytical(out/'current/full_fundamentals.parquet',{'round7':out/'basic/full_fundamentals.parquet'},out/'analytical_long.parquet',out/'analytical_wide.parquet')
    for path,h in inputs.items():assert compute_file_sha256(Path(path))==h,path
    dump(out/'reprocessamento_manifesto.json',dict(inputs=inputs,code=code,stages=summaries,integration=integration,companies=selected,downloads=False,original_inputs_preserved=True))
    print('Rebuild complete',integration,flush=True)
if __name__=='__main__':main()
