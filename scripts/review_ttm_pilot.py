"""Three-way, local 48-observation pilot; no panel publication or downloads."""
import argparse,hashlib,io,json,subprocess,sys,zipfile
from decimal import Decimal
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.quarterly_research import QuarterlyResearch
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.utils.files import compute_file_sha256

def write_json(path,obj):path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,default=str),encoding='utf8')

def selected_direct(node):
    if isinstance(node,dict):
        if node.get('selected_route')=='reported_exact_twelve_months':return True
        # Alternative-route evidence must not masquerade as a dependency.
        return any(selected_direct(v) for k,v in node.items() if k not in ('reported_route','quarter_sum_route'))
    if isinstance(node,list):return any(selected_direct(v) for v in node)
    return False

def classify(row):
    before,after=row['value_aud01'],row['value_revision'];reasons=row['reasons_revision']
    if before==after:return 'Outra causa','Preservado; nenhuma mudança de valor/disponibilidade'
    if after is not None:
        if selected_direct(json.loads(row['calculation_json'])):
            return 'Recuperação por valor diretamente reportado','Janela exata reportada, diretamente ou por dependência; sem liberar Q4'
        return 'Recuperação por derivação comprovada','Componentes e controles da rota derivados preservados'
    if any(r.startswith('incompatible') or r=='direct_derived_disagreement' for r in reasons):
        return 'Restrição necessária por incompatibilidade',';'.join(reasons)
    if any('context_insufficient' in r or 'unproven_after_restatement' in r for r in reasons):
        return 'Restrição por contexto insuficiente',';'.join(reasons)
    return 'Outra causa',';'.join(reasons)

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    old=ROOT/'data/audits/correcoes_comparativas_20260917'
    frozen=ROOT/'data/exports/mestrado_20260916_200025/painel_validado_v4'
    paths=[frozen/'basic_config.json',frozen/'account_controls.parquet',
        ROOT/'data/research/round6/candidate_accounts.parquet',ROOT/'data/research/round6/documents.parquet',
        old/'indicators_before.parquet',old/'indicators_after.parquet']
    hashes={str(p):compute_file_sha256(p) for p in paths}
    cfg=json.loads(paths[0].read_text(encoding='utf8'));cfg['output']=str(out/'pilot')
    config=out/'pilot_config.json';write_json(config,cfg);service=QuarterlyResearch(config)
    before=pl.read_parquet(paths[-2]);aud=pl.read_parquet(paths[-1])
    ids=sorted(aud['company_id'].unique().to_list())
    accounts=pl.scan_parquet(paths[2]).filter(pl.col('company_id').is_in(ids)).collect()
    documents=pl.scan_parquet(paths[3]).filter(pl.col('company_id').is_in(ids)).collect()
    signature=hashlib.sha256(json.dumps({'inputs':hashes,'code':service.code},sort_keys=True).encode()).hexdigest()
    checkpoint=out/'checkpoint.json';state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
    target=out/'indicators_revision.parquet';reused=state.get('signature')==signature and target.exists() and state.get('hash')==compute_file_sha256(target)
    if reused:result=pl.read_parquet(target)
    else:
        rows=[]
        for cid in ids:
            ac=accounts.filter(pl.col('company_id')==cid).to_dicts();dd=documents.filter(pl.col('company_id')==cid).to_dicts()
            for obs in service.observations(dd):
                if '2021-01-01'<=obs['reference_date']<='2023-12-31':rows.extend(service.transform(ac,dd,obs))
        result=pl.DataFrame(rows,infer_schema_length=None);result.write_parquet(target)
        write_json(checkpoint,{'signature':signature,'hash':compute_file_sha256(target)})
    keys=['company_id','reference_date','variable']
    for f in (before,aud,result):assert f.select(keys).unique().height==f.height==1344
    assert result.select('company_id','reference_date').unique().height==48
    comp=before.select(*keys,pl.col('value').alias('value_baseline'),pl.col('reasons').alias('reasons_baseline')).join(
        aud.select(*keys,pl.col('value').alias('value_aud01'),pl.col('reasons').alias('reasons_aud01')),on=keys,validate='1:1').join(
        result.rename({'value':'value_revision','reasons':'reasons_revision'}),on=keys,validate='1:1')
    categories=[classify(r) for r in comp.to_dicts()]
    comp=comp.with_columns(pl.Series('classification',[v[0] for v in categories]),pl.Series('explanation',[v[1] for v in categories]),
        (~pl.col('value_revision').eq_missing(pl.col('value_aud01'))).alias('changed_vs_aud01'),
        (~pl.col('value_revision').eq_missing(pl.col('value_baseline'))).alias('changed_vs_baseline'))
    comp.write_parquet(out/'comparison_cells.parquet')
    csv=comp.with_columns([pl.col(c).cast(pl.List(pl.String)).list.join(';') for c,t in comp.schema.items() if isinstance(t,pl.List)])
    csv.write_csv(out/'comparison_cells.csv');csv.filter(pl.col('changed_vs_aud01')).write_csv(out/'changes.csv')
    for dims,name in [(['company_id'],'company'),(['variable'],'variable'),(['company_id','variable'],'company_variable')]:
        summary=comp.group_by(dims).agg(pl.len().alias('cells'),*[pl.col('value_'+k).is_not_null().sum().alias(k+'_available') for k in ['baseline','aud01','revision']],
            pl.col('changed_vs_aud01').sum().alias('changed_vs_aud01'),pl.col('changed_vs_baseline').sum().alias('changed_vs_baseline')).sort(dims)
        summary.write_csv(out/f'coverage_{name}.csv')
    comp.filter(pl.col('changed_vs_aud01')).group_by('company_id','variable','classification').len().write_csv(out/'change_counts.csv')
    restricted=comp.filter(pl.col('value_revision').is_null())
    statuses=[]
    for r in restricted.to_dicts():
        reasons=r['reasons_revision']
        if any(x.startswith('incompatible') or x in {'direct_derived_disagreement','accounting_reconciliation_divergence'} for x in reasons):
            statuses.append('Restrição necessária por incompatibilidade')
        elif any('context_insufficient' in x or 'unproven_after_restatement' in x for x in reasons):
            statuses.append('Restrição por contexto insuficiente')
        else:statuses.append('Outra causa, detalhada nos motivos')
    restricted=restricted.with_columns(pl.Series('restriction_classification',statuses))
    restricted.write_parquet(out/'remaining_restrictions.parquet')
    restricted.group_by('company_id','restriction_classification').len().write_csv(out/'remaining_restriction_counts.csv')
    assert not comp.filter(pl.col('variable').str.ends_with('_quarter')&pl.col('changed_vs_aud01')).height
    # Corroborate WEG against the original local CVM CSV, not merely a prior panel.
    cid='BR_CVM_005410';ac=accounts.filter(pl.col('company_id')==cid).to_dicts();dd=documents.filter(pl.col('company_id')==cid).to_dicts()
    obs=next(o for o in service.observations(dd) if o['reference_date']=='2023-12-31')
    engine=KnowledgeQuarters(service.controlled_rows(ac),dd,obs,cfg.get('consolidated',True),cfg.get('tolerance_brl','0.01'),
        [b['date'] for b in service.breaks if b['company_id']==cid],cfg.get('precision_evidence',{}))
    archive=ROOT/'data/raw/cvm/dfp/dfp_cia_aberta_2023.zip';hashes[str(archive)]=compute_file_sha256(archive)
    evidence=[]
    with zipfile.ZipFile(archive) as z:
        for m in service.maps:
            if m['kind']!='flow':continue
            cell=engine.ttm(m,'2023-12-31')
            direct_ids=set(cell.calculation.get('reported_route',{}).get('origins',[]))
            for r in ac:
                if r['canonical_id'] not in direct_ids:continue
                csv_name=r['source_csv'][0] if isinstance(r['source_csv'],list) else r['source_csv']
                raw=pl.read_csv(io.BytesIO(z.read(csv_name)),separator=';',encoding='latin1',infer_schema=False).filter(
                    (pl.col('CD_CVM').str.pad_start(6,'0')=='005410')&(pl.col('DT_REFER')==r['reference_date'])&
                    (pl.col('VERSAO').cast(pl.Int64)==r['filing_version'])&(pl.col('CD_CONTA')==r['account_code'])&
                    (pl.col('DT_INI_EXERC')==r['start_date'])&(pl.col('DT_FIM_EXERC')==r['end_date']))
                assert raw.height==1
                original=raw.row(0,named=True);factor=Decimal(1000) if original['ESCALA_MOEDA']=='MIL' else Decimal(1)
                source_value=Decimal(original['VL_CONTA'].replace(',','.'))*factor
                assert source_value==r['analytic_value']==cell.value
                evidence.append({'variable':m['variable']+'_ttm','source':str(archive),'source_csv':csv_name,'source_sha256':hashes[str(archive)],
                    'raw_csv':original,'canonical_source':r,'normalized_source_value':str(source_value),'selected_value':str(cell.value),
                    'route':cell.formula,'calculation':cell.calculation})
    write_json(out/'WEG_source_evidence.json',evidence)
    gpa=result.filter((pl.col('company_id')=='BR_CVM_014826')&(
        ((pl.col('reference_date')=='2022-12-31')&(pl.col('variable')=='revenue_quarter'))|
        ((pl.col('reference_date')=='2023-09-30')&(pl.col('variable').is_in(['revenue_ttm','revenue_ttm_yoy'])))))
    assert gpa.height==3 and gpa['value'].null_count()==3
    gpa.write_parquet(out/'GPA_guard_preserved.parquet')
    for p,h in hashes.items():assert compute_file_sha256(Path(p))==h,p
    baseline=json.loads((out/'before_hashes.json').read_text(encoding='utf8'))
    modifications=[p for p,h in baseline.items() if compute_file_sha256(Path(p))!=h]
    protected=[p for p in modifications if p.startswith(('data','config')) or p.endswith('.xlsx')]
    assert not protected,protected
    write_json(out/'manifest.json',{'inputs':hashes,'code':service.code,'reused':reused,'signature':signature,
        'companies':ids,'observations':48,'cells':1344,'source_evidence_rows':len(evidence),'modifications':modifications,
        'checked_hashes':len(baseline),'protected_changes':protected,'downloads':False,'panel_promoted':False,
        'changes':comp.group_by('classification','changed_vs_aud01').len().to_dicts()})
    (out/'git_after.txt').write_text(subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),encoding='utf8')
    print((out/'coverage_company.csv').read_text());print('checkpoint reused:',reused)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
