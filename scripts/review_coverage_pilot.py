"""Bounded comparison of existing production services; never regenerate the universe."""
import argparse,hashlib,json,sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.quarterly_research import QuarterlyResearch
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.services.research_conventions import ResearchConventions
from marketdata.services.analytical_export import integrate_analytical
from marketdata.utils.files import compute_file_sha256 as sha
OUT=Path('data/audits/revisao_cobertura_ttm_ebitda_20260917')
V5=Path('data/exports/mestrado_20260916_200025/painel_candidato_v5')
V4=V5.with_name('painel_validado_v4')
KEY=['company_id','reference_date','variable']
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    path=out/'pilot_selection.json'
    if not path.exists():
        prior=pl.read_parquet('data/audits/revisao_rotas_ttm_20260917/indicators_revision.parquet').select('company_id','reference_date').unique()
        extra=pl.scan_parquet(V5/'analytical_long.parquet').filter(pl.col('company_id').is_in(['BR_CVM_010456','BR_CVM_020087','BR_CVM_003980','BR_CVM_013986']) &
            pl.col('reference_date').str.slice(0,4).is_in(['2018','2023'])).select('company_id','reference_date').unique().collect()
        dump(path,pl.concat([prior,extra]).sort('company_id','reference_date').to_dicts())
    selected=pl.DataFrame(json.loads(path.read_text(encoding='utf8')));ids=selected['company_id'].unique().to_list()
    assert len(ids)<=10,'Pilot is deliberately bounded; use another tool for a full run'
    docs=pl.read_parquet('data/research/round6/documents.parquet').filter(pl.col('company_id').is_in(ids))
    code={str(p):sha(p) for p in [*Path('marketdata/analytics').glob('*.py'),*Path('marketdata/services').glob('*.py'),Path(__file__)]}
    inputs={str(p):sha(p) for p in [path,V5/'analytical_long.parquet',Path('data/research/round6/documents.parquet')]}
    stages=[('basic',QuarterlyResearch,'data/research/round6/candidate_accounts.parquet'),
        ('legacy',AdvancedResearch,'data/research/round9/analytics/candidate_accounts.parquet'),
        ('current',ResearchConventions,'data/research/round10/analytics/candidate_accounts.parquet')]
    for name,_,cache in stages:
        cfg=json.loads((V4/f'{name}_config.json').read_text(encoding='utf8'))
        paths=[Path(cache),V4/f'{name}_config.json',Path(cfg['dictionary']),Path(cfg['accounting_breaks'])]
        if cfg.get('account_controls'):paths.append(Path(cfg['account_controls']))
        for p in paths:inputs[str(p)]=sha(p)
    signature=hashlib.sha256(json.dumps({'code':code,'inputs':inputs},sort_keys=True).encode()).hexdigest()
    counts=[]
    for name,cls,cache in stages:
        cfg=json.loads((V4/f'{name}_config.json').read_text(encoding='utf8'));cfg['output']=str(out/name)
        if cfg.get('preserve_variables'):cfg['preserve_from']=str(out/'legacy/full_fundamentals.parquet')
        cp=out/f'{name}_config.json';dump(cp,cfg);service=cls(cp)
        ac=pl.read_parquet(cache).filter(pl.col('company_id').is_in(ids));reused=0
        for cid in sorted(ids):
            dest=out/name/'companies'/f'{cid}.parquet';dest.parent.mkdir(parents=True,exist_ok=True)
            checkpoint=dest.with_suffix('.checkpoint.json');state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
            if state.get('signature')==signature and dest.exists() and sha(dest)==state['hash']:reused+=1;continue
            periods=set(selected.filter(pl.col('company_id')==cid)['reference_date'])
            rows=ac.filter(pl.col('company_id')==cid).to_dicts();dd=docs.filter(pl.col('company_id')==cid).to_dicts();results=[]
            for obs in service.observations(dd):
                if obs['reference_date'] in periods:results.extend(service.transform(rows,dd,obs))
            result=pl.DataFrame(results,infer_schema_length=None);assert not result.select(KEY).is_duplicated().any()
            result.write_parquet(dest);dump(checkpoint,{'signature':signature,'hash':sha(dest)})
            print(name,cid,len(periods),flush=True)
        pl.concat([pl.scan_parquet(out/name/'companies'/f'{cid}.parquet') for cid in sorted(ids)],how='diagonal_relaxed').sink_parquet(out/name/'full_fundamentals.parquet')
        counts.append({'stage':name,'reused':reused,'computed':len(ids)-reused})
    integrate_analytical(out/'current/full_fundamentals.parquet',{'round7':out/'basic/full_fundamentals.parquet'},out/'analytical_long.parquet',out/'analytical_wide.parquet')
    new=pl.read_parquet(out/'analytical_long.parquet');old=pl.read_parquet(V5/'analytical_long.parquet').join(selected,on=['company_id','reference_date'],how='semi')
    assert new.select(KEY).sort(KEY).equals(old.select(KEY).sort(KEY))
    compare=new.join(old.select(KEY+['value','reasons','formula']),on=KEY,suffix='_v5',validate='1:1').with_columns(
        pl.when(pl.col('value').eq_missing(pl.col('value_v5'))).then(pl.lit('preservado'))
        .when(pl.col('value_v5').is_null()).then(pl.lit('recuperado'))
        .when(pl.col('value').is_null()).then(pl.lit('restringido')).otherwise(pl.lit('alterado')).alias('change'),
        ((pl.col('reference_date').str.slice(5,2).cast(pl.Int32)-1)//3+1).alias('quarter'))
    compare.write_parquet(out/'comparison_cells.parquet')
    compare.select(KEY+['value_v5','value','change','formula','formula_v5',pl.col('reasons').list.join(';'),pl.col('reasons_v5').list.join(';')]).write_csv(out/'comparison_cells.csv')
    for dims,label in [(['variable','quarter'],'indicator_quarter'),(['company_id','variable'],'company_indicator'),(['company_id'],'company')]:
        compare.group_by(dims).agg(pl.len().alias('cells'),pl.col('value_v5').is_not_null().sum().alias('before'),pl.col('value').is_not_null().sum().alias('after'),
            (pl.col('change')=='recuperado').sum().alias('recovered'),(pl.col('change')=='restringido').sum().alias('restricted'),(pl.col('change')=='alterado').sum().alias('changed')).sort(dims).write_csv(out/f'coverage_{label}.csv')
    base=pl.read_parquet(out/'basic/full_fundamentals.parquet')
    prior=pl.read_parquet('data/audits/revisao_rotas_ttm_20260917/indicators_revision.parquet')
    pilot=base.join(prior.select(KEY+['value']),on=KEY,suffix='_prior_pilot',validate='1:1')
    assert pilot.height==1344
    pilot.write_parquet(out/'original_48_comparison.parquet')
    gpa=new.filter((pl.col('company_id')=='BR_CVM_014826')&(((pl.col('reference_date')=='2023-09-30')&pl.col('variable').is_in(['round7__revenue_ttm','revenue_ttm_yoy']))|
        ((pl.col('reference_date')=='2022-12-31')&pl.col('variable').is_in(['revenue_quarter','round7__revenue_quarter']))))
    assert gpa.height==4 and gpa['value'].null_count()==4
    gpa.write_parquet(out/'GPA_restrictions_preserved.parquet')
    for p,h in inputs.items():assert sha(Path(p))==h,p
    dump(out/'pilot_manifest.json',{'signature':signature,'code':code,'inputs':inputs,'stages':counts,'companies':len(ids),'observations':selected.height,
        'cells':new.height,'changes':compare.group_by('change').len().to_dicts(),'full_universe_regenerated':False,'methodology_proposals_applied':False})
    print(json.dumps({'stages':counts,'observations':selected.height,'changes':compare.group_by('change').len().to_dicts()}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=OUT);run(p.parse_args().output)
