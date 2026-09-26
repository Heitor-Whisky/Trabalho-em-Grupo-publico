"""Compare two freshly computed scenarios; no formulas or sample selection changes."""
import argparse, json, shutil, sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.analytical_export import export_bytes
from marketdata.utils.files import compute_file_sha256 as sha
K=['company_id','reference_date'];KEY=K+['variable']

def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def save(out,name,frame):
    frame.write_parquet(out/(name+'.parquet'),compression='zstd')
    (out/(name+'.csv')).write_bytes(export_bytes(frame,'csv'))

def compare(config):
    cfg=json.loads(Path(config).read_text(encoding='utf8'));out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=True)
    base=Path(cfg['baseline']);paths={p:Path(cfg['scenarios'][p]) for p in ['A','B']}
    manifests={p:json.loads((d/'regeneration_manifest.json').read_text(encoding='utf8')) for p,d in paths.items()}
    assert manifests['A']['code']==manifests['B']['code'],'Different productive code'
    for p,m in manifests.items():
        for file,expected in m['code'].items():assert sha(Path(file))==expected,('changed code',file)
    excluded={str(Path(cfg['run_configs'][p])) for p in ['A','B']}|{str(Path(cfg['policies'][p])) for p in ['A','B']}
    signed=[{k:v for k,v in manifests[p]['inputs'].items() if k not in excluded} for p in ['A','B']]
    assert signed[0]==signed[1],'Different frozen inputs or analytical definitions'
    scans={p:pl.scan_parquet(d/'analytical_long.parquet') for p,d in paths.items()}
    fields=KEY+['value','value_decimal','status','reasons','formula','evidence_class','hypothesis_dependent','canonical_components',
        'knowledge_date','observation_document','filing_version','consolidated','calculation_warnings']
    frames={p:s.select(fields).collect().sort(KEY) for p,s in scans.items()}
    contract=KEY+['knowledge_date','observation_document','filing_version','consolidated']
    assert frames['A'].select(contract).equals(frames['B'].select(contract))
    variables=sorted(frames['A']['variable'].unique())
    assert len(variables)==len(cfg['expected_variables']) and variables==sorted(cfg['expected_variables'])
    companies=pl.read_parquet(base/'empresas_277.parquet')
    sector=pl.read_parquet(cfg['company_reference']).select(pl.col('internal_company_id').alias('company_id'),
        pl.col('setor_atividade_cvm').fill_null('Não informado').alias('sector')).unique()
    sector=sector.filter(pl.col('company_id').is_in(companies['company_id'].implode()))
    assert not sector['company_id'].is_duplicated().any()
    companies=companies.join(sector,on='company_id',how='left',validate='1:1').with_columns(pl.col('sector').fill_null('Não informado'))
    save(out,'empresas',companies)
    shutil.copyfile(base/'excluidas_60.parquet',out/'excluidas_60.parquet')
    c=frames['A'].join(frames['B'],on=KEY,suffix='_B',validate='1:1').rename({'value':'value_A','value_decimal':'decimal_A','value_decimal_B':'decimal_B'})
    c=c.with_columns(pl.when(pl.col('value_A').is_null()&pl.col('value_B').is_null()).then(pl.lit('restricao_mantida'))
        .when(pl.col('value_A').is_null()).then(pl.when(pl.col('hypothesis_dependent_B')).then(pl.lit('recuperado_por_hipotese')).otherwise(pl.lit('recuperado_sem_hipotese_investigar')))
        .when(pl.col('value_B').is_null()).then(pl.lit('nova_restricao_investigar'))
        .when(pl.col('value_A')!=pl.col('value_B')).then(pl.lit('alteracao_numerica_investigar'))
        .otherwise(pl.lit('valor_preservado')).alias('change'),pl.col('reference_date').str.slice(0,4).alias('year'),
        ((pl.col('reference_date').str.slice(5,2).cast(pl.Int32)-1)//3+1).alias('quarter'))
    c=c.join(companies.select('company_id','name','sector'),on='company_id',validate='m:1')
    c.write_parquet(out/'comparacao_celulas.parquet',compression='zstd')
    changes=c.filter(pl.col('change').is_in(['recuperado_por_hipotese','recuperado_sem_hipotese_investigar','nova_restricao_investigar','alteracao_numerica_investigar']))
    save(out,'alteracoes',changes)
    for dims,label in [(['change'],'resumo'),(['variable','change'],'variavel'),(['company_id','name','change'],'companhia'),(['sector','change'],'setor'),(['year','quarter','change'],'ano_trimestre')]:
        save(out,'comparacao_'+label,c.group_by(dims).agg(pl.len().alias('cells'),pl.col('company_id').n_unique().alias('companies')).sort(dims))
    save(out,'transicao_evidencia',c.group_by('change','evidence_class','evidence_class_B').agg(pl.len().alias('cells')).sort('change','evidence_class','evidence_class_B'))
    frozen=pl.read_parquet(base/'painel_integrado.parquet').sort(K)
    metadata=[x for x in frozen.columns if x not in variables]
    joint=[];panels={};all_av=[];composition=[]
    for policy,s in scans.items():
        wide=pl.read_parquet(paths[policy]/'analytical_wide.parquet').sort(K)
        assert wide.select(K).equals(frozen.select(K)) and not wide.select(K).is_duplicated().any()
        obs=s.select(K+['knowledge_date','observation_document','filing_version']).unique().collect().sort(K)
        assert obs.equals(frozen.select(obs.columns)),'Cutoff/document changed'
        panel=frozen.select(metadata).join(wide,on=K,validate='1:1',maintain_order='left')
        assert panel.select(metadata).equals(frozen.select(metadata))
        panels[policy]=panel;panel.write_parquet(out/f'painel_{policy}.parquet',compression='zstd')
        (out/f'painel_{policy}.csv').write_bytes(export_bytes(panel,'csv'))
        availability=frames[policy].select(KEY+['value','evidence_class','hypothesis_dependent']).with_columns(
            pl.lit(policy).alias('policy'),pl.col('value').is_not_null().alias('available'),pl.col('reference_date').str.slice(0,4).alias('year'),
            ((pl.col('reference_date').str.slice(5,2).cast(pl.Int32)-1)//3+1).alias('quarter')).join(companies.select('company_id','sector'),on='company_id',validate='m:1')
        all_av.append(availability)
        flags=panel.select(K).with_columns(pl.lit(policy).alias('policy'))
        groups={v:[v] for v in variables}|cfg['joint_sets']
        for group,cols in groups.items():
            ready=panel.with_columns(pl.all_horizontal(pl.col(cols).is_not_null()).alias('ready'))
            for horizon in [0,3,6,12]:
                available=ready.filter(pl.col('ready')&(pl.col(f'return_yahoo_adj_{horizon}m').is_not_null() if horizon else pl.lit(True)))
                joint.append({'policy':policy,'set':group,'variables':'; '.join(cols),'horizon_months':horizon,'year':'Todos',
                    'observations':available.height,'companies':available['company_id'].n_unique()})
                for year in sorted(panel['reference_date'].str.slice(0,4).unique()):
                    yy=available.filter(pl.col('reference_date').str.starts_with(year))
                    joint.append({'policy':policy,'set':group,'variables':'; '.join(cols),'horizon_months':horizon,'year':year,
                        'observations':yy.height,'companies':yy['company_id'].n_unique()})
                if group in cfg['joint_sets']:
                    composition.append(available.select(K).with_columns(pl.lit(policy).alias('policy'),pl.lit(group).alias('set'),pl.lit(horizon).alias('horizon_months')))
    save(out,'cobertura_conjunta',pl.DataFrame(joint))
    warnings=pl.concat([s.select(KEY+['value','calculation_warnings']).filter(pl.col('calculation_warnings').list.len()>0)
        .with_columns(pl.lit(p).alias('policy')) for p,s in scans.items()],how='diagonal_relaxed').collect()
    save(out,'alertas_calculo',warnings)
    pl.concat(composition).write_parquet(out/'composicao_conjuntos.parquet',compression='zstd')
    av=pl.concat(all_av);av.write_parquet(out/'disponibilidade.parquet',compression='zstd')
    for dims,label in [(['variable'],'variavel'),(['company_id','variable'],'companhia_variavel'),(['sector','variable'],'setor'),(['year','quarter','variable'],'ano_trimestre'),(['quarter','variable'],'trimestre'),(['evidence_class'],'classe_evidencia')]:
        save(out,'cobertura_'+label,av.group_by(['policy']+dims).agg(pl.len().alias('total'),pl.col('available').sum().alias('available'),
            pl.col('company_id').filter(pl.col('available')).n_unique().alias('companies'),
            (pl.col('hypothesis_dependent')&pl.col('available')).sum().alias('hypothesis_available')).sort(['policy']+dims))
    for policy in ['A','B']:
        available=av.filter((pl.col('policy')==policy)&pl.col('available'))
        history=available.group_by('company_id','variable').agg(pl.len().alias('observations'),pl.col('year').n_unique().alias('years'),
            pl.col('reference_date').min().alias('first'),pl.col('reference_date').max().alias('last'))
        save(out,'historico_'+policy,history)
    # Source timing includes imported exact-period disclosures, not old values.
    origins=pl.concat([pl.scan_parquet(p).select('canonical_id','filing_date') for p in cfg['account_caches']]).unique()
    cat=json.loads(Path(cfg['disclosed_values']).read_text(encoding='utf8'))
    ext=pl.DataFrame([{'canonical_id':'disclosed:'+r['id'],'filing_date':r['available_date']} for r in cat['records']])
    origins=pl.concat([origins,ext.lazy()]).unique()
    temporal={}
    for policy,s in scans.items():
        uses=s.filter(pl.col('value').is_not_null()).select('knowledge_date','canonical_components').explode('canonical_components').filter(pl.col('canonical_components').is_not_null()).unique()
        joined=uses.join(origins,left_on='canonical_components',right_on='canonical_id',how='left')
        result=joined.select(pl.len().alias('origin_cutoffs'),(pl.col('filing_date')>pl.col('knowledge_date')).sum().alias('future'),pl.col('filing_date').is_null().sum().alias('missing')).collect().row(0,named=True)
        assert not result['future'] and not result['missing'],result
        temporal[policy]=result
    # Check known restrictions from external audit plan, never issuer rules in engines.
    known=[]
    for case in cfg['known_cases']:
        for policy,s in scans.items():
            rows=s.filter((pl.col('company_id')==case['company_id'])&(pl.col('reference_date')==case['reference_date'])&pl.col('variable').is_in(case['variables'])).collect()
            assert rows.height==len(case['variables'])
            if case.get('must_remain_null'):assert rows['value'].null_count()==rows.height,(policy,case)
            known.extend(rows.select(KEY+['value','reasons','formula','hypothesis_dependent']).with_columns(pl.lit(policy).alias('policy')).to_dicts())
    save(out,'casos_conhecidos',pl.DataFrame(known,infer_schema_length=None))
    # Context only: A versus old v5 includes earlier engine corrections as well
    # as documentary evidence/imports. It is never an estimate of B's gain.
    prior=pl.scan_parquet(cfg['prior_documentary_baseline']).select(KEY+['value'])
    new_evidence=scans['A'].select(KEY+['value','evidence_class','formula']).join(prior,on=KEY,suffix='_before',validate='1:1').filter(pl.col('value').is_not_null()&pl.col('value_before').is_null()).collect()
    save(out,'ganhos_A_vs_v5_contexto',new_evidence)
    summary={'companies':companies.height,'observations':frozen.height,'variables':len(variables),'cells_each':frames['A'].height,
        'changes':c.group_by('change').len().sort('change').to_dicts(),'temporal':temporal,
        'same_code':True,'same_frozen_inputs':True,'frozen_returns_liquidity_metadata_identical':True,
        'run_ids':{p:m['run_id'] for p,m in manifests.items()},'sector_source':cfg['company_reference'],
        'sector_not_point_in_time':True,'A_gains_vs_old_v5_includes_prior_engine_changes':new_evidence.height}
    dump(out/'comparison_validation.json',summary);print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config');compare(p.parse_args().config)
