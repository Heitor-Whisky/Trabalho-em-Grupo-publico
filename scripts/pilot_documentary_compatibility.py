"""Bounded documentary pilot over frozen local inputs. No extraction/downloads."""
import argparse,csv,hashlib,io,json,sys,zipfile
from decimal import Decimal
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.documentary_evidence import source_identity,DocumentaryEvidence
from marketdata.services.quarterly_research import QuarterlyResearch
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.services.research_conventions import ResearchConventions
from marketdata.services.analytical_export import integrate_analytical
O=Path('data/audits/piloto_evidencia_documental_20260918')
V4=Path('data/exports/mestrado_20260916_200025/painel_validado_v4')
KEY=['company_id','reference_date','variable']
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def selection():return json.loads((O/'cases_selection.json').read_text())
def config(stage,mode):
    d=json.loads((V4/f'{stage}_config.json').read_text(encoding='utf8'));d['output']=str(O/mode/stage)
    if mode=='after':d['documentary_evidence']=str(O/'evidence_catalog_v1.json')
    if d.get('preserve_variables'):d['preserve_from']=str(O/mode/'legacy/full_fundamentals.parquet')
    p=O/f'{mode}_{stage}_config.json';dump(p,d);return p
def prepare():
    cases=selection();ids=sorted({c['company_id'] for c in cases})
    service=QuarterlyResearch(config('basic','before'))
    accounts=pl.read_parquet('data/research/round6/candidate_accounts.parquet').filter(pl.col('company_id').is_in(ids))
    docs=pl.read_parquet('data/research/round6/documents.parquet').filter(pl.col('company_id').is_in(ids))
    output=[];wanted={}
    for c in cases:
        rows=service.controlled_rows(accounts.filter(pl.col('company_id')==c['company_id']).to_dicts())
        dd=docs.filter(pl.col('company_id')==c['company_id']).to_dicts()
        obs=next(o for o in service.observations(dd) if o['reference_date']==c['reference_date'])
        e=KnowledgeQuarters(rows,dd,obs,True,service.cfg.get('tolerance_brl','.01'),
                            [b['date'] for b in service.breaks if b['company_id']==c['company_id']],service.cfg.get('precision_evidence',{}))
        m=next(m for m in service.maps if m['variable']==c['concept']);r=e.ttm_accumulated(m,c['reference_date'])
        origins=[x for part in r.calculation['component_origins'] for x in part]
        operands=[next(x for x in e.history if x['canonical_id']==k) for k in origins]
        # Also inspect original ITR and subsequent comparatives for the subtracted period.
        period=r.calculation['component_periods'][2]
        history=[x for x in e.history if x['start_date']==period[0] and x['end_date']==period[1] and x['account_code']==m['code'] and x['statement_type'] in m['statements']]
        for x in operands+history:wanted[x['canonical_id']]=x
        output.append(c|{'observation':obs,'operands':[source_identity(x) for x in operands],
                         'comparable_period_history':[source_identity(x) for x in history],
                         'baseline':{'value':r.value,'reasons':sorted(r.reasons),'calculation':r.calculation}})
    dump(O/'cases_operands.json',output)
    groups={}
    for r in wanted.values():
        member=r['source_csv'][0] if isinstance(r['source_csv'],list) else r['source_csv']
        filename=f"{r['document_type'].lower()}_cia_aberta_{r['reference_date'][:4]}.zip"
        groups.setdefault((filename,member),[]).append(r)
    checks=[]
    for (filename,member),wanted_rows in groups.items():
        paths=list(Path('data/research/round3/raw').glob(filename))+list(Path('data/raw/cvm').glob('*/'+filename));assert paths
        archive=paths[0]
        def key(r,raw=False):
            if raw:return(r['CD_CVM'].zfill(6),r['DT_REFER'],int(r['VERSAO']),r['CD_CONTA'],r.get('DT_INI_EXERC') or None,r['DT_FIM_EXERC'],r['ORDEM_EXERC'])
            return(str(r['cd_cvm']).zfill(6),r['reference_date'],r['filing_version'],r['account_code'],r['start_date'],r['end_date'],r['exercise_order'])
        requested={key(r):r for r in wanted_rows};found={k:[] for k in requested}
        with zipfile.ZipFile(archive) as z:
            for n,r in enumerate(csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'),2):
                k=key(r,True)
                if k in found:found[k].append({'line':n,**r})
        for k,r in requested.items():
            raw=found[k];assert raw
            values={Decimal(x['VL_CONTA'].replace(',','.')) for x in raw}
            assert values=={Decimal(str(r['value_original_canonical']))}
            scale={x['ESCALA_MOEDA'] for x in raw};assert len(scale)==1
            factor={'MIL':Decimal(1000),'UNIDADE':Decimal(1)}[next(iter(scale))]
            checks.append({'canonical_id':r['canonical_id'],'archive':str(archive),'sha256':sha(archive),'member':member,
                           'raw_rows':raw,'normalized':str(next(iter(values))*factor),'factor':str(factor),'status':'matched_original_csv'})
    dump(O/'independent_source_checks.json',checks)
    print(json.dumps({'cases':len(output),'raw_checks':len(checks)}))

def run():
    cases=selection();selected=pl.DataFrame(cases).select('company_id','reference_date').unique();ids=selected['company_id'].unique().to_list()
    assert len(cases)<=8 and len(ids)<=8
    DocumentaryEvidence.load(O/'evidence_catalog_v1.json')
    docs=pl.read_parquet('data/research/round6/documents.parquet').filter(pl.col('company_id').is_in(ids))
    stages=[('basic',QuarterlyResearch,'data/research/round6/candidate_accounts.parquet'),('legacy',AdvancedResearch,'data/research/round9/analytics/candidate_accounts.parquet'),('current',ResearchConventions,'data/research/round10/analytics/candidate_accounts.parquet')]
    inputs={str(p):sha(p) for p in [O/'cases_selection.json',O/'evidence_catalog_v1.json',Path('data/research/round6/documents.parquet')]}
    code={str(p):sha(p) for p in [*Path('marketdata/analytics').glob('*.py'),*Path('marketdata/services').glob('*.py'),Path(__file__)]}
    counts=[]
    for mode in ['before','after']:
        for stage,cls,cache in stages:
            cp=config(stage,mode);svc=cls(cp);ac=pl.read_parquet(cache).filter(pl.col('company_id').is_in(ids))
            for p in [cp,Path(cache),Path(svc.cfg['dictionary']),Path(svc.cfg['accounting_breaks']),Path(svc.cfg['account_controls'])]:inputs[str(p)]=sha(p)
            sig=hashlib.sha256(json.dumps({'code':code,'service_code':svc.code,'inputs':inputs,'mode':mode,'stage':stage},sort_keys=True).encode()).hexdigest()
            reused=0
            for cid in sorted(ids):
                dest=O/mode/stage/'companies'/f'{cid}.parquet';dest.parent.mkdir(parents=True,exist_ok=True);checkpoint=dest.with_suffix('.checkpoint.json')
                state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
                if state.get('signature')==sig and dest.exists() and sha(dest)==state['sha256']:reused+=1;continue
                dd=docs.filter(pl.col('company_id')==cid).to_dicts();rows=ac.filter(pl.col('company_id')==cid).to_dicts();out=[]
                periods=set(selected.filter(pl.col('company_id')==cid)['reference_date'])
                for obs in svc.observations(dd):
                    if obs['reference_date'] in periods:out.extend(svc.transform(rows,dd,obs))
                f=pl.DataFrame(out,infer_schema_length=None);assert not f.select(KEY).is_duplicated().any();f.write_parquet(dest)
                dump(checkpoint,{'signature':sig,'sha256':sha(dest)})
            pl.concat([pl.read_parquet(O/mode/stage/'companies'/f'{cid}.parquet') for cid in sorted(ids)],how='diagonal_relaxed').write_parquet(O/mode/stage/'full_fundamentals.parquet')
            counts.append({'mode':mode,'stage':stage,'reused':reused,'computed':len(ids)-reused})
        integrate_analytical(O/mode/'current/full_fundamentals.parquet',{'round7':O/mode/'basic/full_fundamentals.parquet'},O/mode/'analytical_long.parquet',O/mode/'analytical_wide.parquet')
    before=pl.read_parquet(O/'before/analytical_long.parquet');after=pl.read_parquet(O/'after/analytical_long.parquet')
    assert before.select(KEY).sort(KEY).equals(after.select(KEY).sort(KEY))
    comparison=after.join(before.select(KEY+['value','reasons']),on=KEY,suffix='_before',validate='1:1').with_columns(
        pl.when(pl.col('value').eq_missing(pl.col('value_before'))).then(pl.lit('preserved')).when(pl.col('value_before').is_null()).then(pl.lit('recovered')).when(pl.col('value').is_null()).then(pl.lit('restricted')).otherwise(pl.lit('changed')).alias('change'))
    comparison.write_parquet(O/'comparison_cells.parquet');comparison.select(KEY+['value_before','value','change',pl.col('reasons').list.join(';')]).write_csv(O/'comparison_cells.csv')
    checks={x['canonical_id']:Decimal(x['normalized']) for x in json.loads((O/'independent_source_checks.json').read_text())}
    decisions={x['id']:x for x in json.loads((O/'evidence_catalog_v1.json').read_text())['findings']};results=[]
    for c in json.loads((O/'cases_operands.json').read_text()):
        row=comparison.filter((pl.col('company_id')==c['company_id'])&(pl.col('reference_date')==c['reference_date'])&(pl.col('variable')==c['concept']+'_ttm')).row(0,named=True)
        numbers=[checks[x['canonical_id']] for x in c['operands']];answer=numbers[0]+numbers[1]-numbers[2]
        if row['value'] is not None:assert Decimal(row['value_decimal'])==answer
        results.append({k:c[k] for k in ['case_id','company_id','reference_date','concept']}|{'decision':decisions[c['case_id']]['conclusion'],'independent_arithmetic':str(answer),'released_value':row['value'],'reasons':';'.join(row['reasons']),'calculation_is_usable':row['value'] is not None})
    pl.DataFrame(results).write_csv(O/'case_results.csv')
    for p,h in inputs.items():assert sha(p)==h,p
    dump(O/'pilot_manifest.json',{'code':code,'inputs':inputs,'stages':counts,'observations':selected.height,'concept_windows':len(cases),'companies':len(ids),'cells':comparison.height,'changes':comparison.group_by('change').len().to_dicts(),'full_regeneration':False})
    print(json.dumps({'stages':counts,'changes':comparison.group_by('change').len().to_dicts()}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);a=p.parse_args();prepare() if a.action=='prepare' else run()
