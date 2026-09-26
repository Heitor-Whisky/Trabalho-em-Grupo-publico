"""Seeded/high-risk arithmetic checks from source components, not policy approval."""
import argparse,csv,io,json,random,sys,zipfile
from decimal import Decimal
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.analytical_export import export_bytes
from marketdata.utils.files import compute_file_sha256 as sha
K=['company_id','reference_date','variable']

def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def evaluate(node,origin):
    if node.get('selected_route'):
        key={'reported_exact_twelve_months':'reported_route','sum_four_consecutive_quarters_at_current_cutoff':'quarter_sum_route','prior_annual_plus_current_ytd_minus_prior_ytd':'accumulated_route'}[node['selected_route']]
        return evaluate(node[key]['calculation'],origin)
    if node.get('equivalent_candidates'):
        values={origin(k) for k in node['equivalent_candidates']}
        if len(values)!=1:raise ValueError('Conflicting original values')
        return values.pop()
    if 'numerator' in node and 'denominator' in node:
        value=evaluate(node['numerator'],origin)/evaluate(node['denominator'],origin)
        if node.get('method','').endswith('-1'):value-=1
        return value
    if node.get('method')=='EBIT_times_one_minus_effective_total_tax_rate_PROXY':
        return evaluate(node['inputs'][0],origin)*(1-evaluate(node['tax_rate'],origin))
    if 'weights' in node:
        return sum((Decimal(str(w))*evaluate(c,origin) for w,c in zip(node['weights'],node['inputs']) if Decimal(str(w))!=0),Decimal(0))
    if node.get('method')=='mean':return sum((evaluate(c,origin) for c in node['inputs']),Decimal(0))/len(node['inputs'])
    if isinstance(node.get('reported'),dict):return evaluate(node['reported'],origin)
    if node.get('method')=='externally_disclosed_exact_period':
        return Decimal(node['sources'][0]['value_original'])*Decimal(str(node['sources'][0]['factor_to_brl']))
    if node.get('policy',{}).get('method')=='normative':return Decimal(str(node['policy']['rate']))
    if set(node)=={'evidence'} and node['evidence'] and all(
            json.dumps(e,sort_keys=True) in origin.zero_evidence for e in node['evidence']):
        return Decimal(0)  # Exact, frozen no-outside-leases attestations only.
    raise ValueError('Unsupported independent arithmetic: '+str(node.get('method')))

def verify(config):
    cfg=json.loads(Path(config).read_text(encoding='utf8'));out=Path(cfg['output']);plan=cfg['sampling']
    run=json.loads(Path(cfg['run_configs']['B']).read_text(encoding='utf8'));zero_records=[]
    for stage in run['stages']:
        settings=json.loads(Path(stage['config']).read_text(encoding='utf8'))
        dictionary=json.loads(Path(settings['dictionary']).read_text(encoding='utf8'))
        zero_records.extend(dictionary.get('no_outside_leases',[]))
    changes=pl.read_parquet(out/'alteracoes.parquet').sort(K)
    recovered=changes.filter(pl.col('change')=='recuperado_por_hipotese')
    rng=random.Random(plan['seed']);records=recovered.select(K).to_dicts()
    picks=[r|{'selection':'seeded_random'} for r in rng.sample(records,min(plan['random_cells'],len(records)))]
    for var in plan['risk_variables']:
        rows=recovered.filter(pl.col('variable')==var).sort('reference_date','company_id').to_dicts()
        if rows:
            for r in [rows[0],rows[-1]][:plan['risk_per_variable']]:picks.append({k:r[k] for k in K}|{'selection':'risk_variable_history_endpoints'})
    q4=recovered.filter(pl.col('formula_B')=='annual_minus_nine_months').sort('reference_date','company_id')
    if q4.height:picks.extend({k:r[k] for k in K}|{'selection':'risk_Q4'} for r in [q4.row(0,named=True),q4.row(-1,named=True)])
    for var in plan.get('magnitude_risk_variables',[]):
        extreme=recovered.filter(pl.col('variable')==var).with_columns(pl.col('value_B').abs().alias('magnitude')).sort('magnitude',descending=True).head(2)
        picks.extend({k:r[k] for k in K}|{'selection':'risk_large_magnitude_not_exclusion'} for r in extreme.to_dicts())
    negative=q4.filter(pl.col('value_B')<0).sort('value_B').head(plan.get('negative_Q4_cells',0))
    picks.extend({k:r[k] for k in K}|{'selection':'risk_negative_Q4_not_automatic_error'} for r in negative.to_dicts())
    for r in changes.filter(pl.col('change')!='recuperado_por_hipotese').to_dicts():
        picks.append({k:r[k] for k in K}|{'selection':'unexpected_change'})
    for case in cfg['known_cases']:
        picks.extend({'company_id':case['company_id'],'reference_date':case['reference_date'],'variable':v,'selection':'known_documentary_case'} for v in case['variables'])
    for case in cfg.get('documentary_sample',[]):
        picks.append({k:case[k] for k in K}|{'selection':'documentary_sample'})
    picks=pl.DataFrame(picks).group_by(K).agg(pl.col('selection').unique().sort().alias('sample_strata')).sort(K)
    picks.write_parquet(out/'amostra_chaves.parquet')
    source=pl.scan_parquet(Path(cfg['scenarios']['B'])/'analytical_long.parquet')
    selected=source.join(picks.lazy(),on=K,validate='1:1').collect().sort(K).to_dicts()
    ids={x for r in selected for x in r['canonical_components'] if not x.startswith('disclosed:')}
    raw=pl.concat([pl.scan_parquet(p).filter(pl.col('canonical_id').is_in(sorted(ids))).collect() for p in cfg['account_caches']],how='diagonal_relaxed').unique('canonical_id')
    origins={r['canonical_id']:r for r in raw.to_dicts()}
    controlfile=Path(cfg['baseline'])/'account_controls.parquet'
    controls={r['canonical_id']:r for r in pl.read_parquet(controlfile).filter(pl.col('canonical_id').is_in(sorted(ids))).to_dicts()}
    checks=[]
    for r in selected:
        used={}
        def get_value(cid):
            row=origins[cid];value=row['analytic_value'];state=None
            assert row['filing_date']<=r['knowledge_date']
            if cid in controls:
                states=[s for s in json.loads(controls[cid]['treatment_timeline']) if s['available_date']<=r['knowledge_date']]
                if states:
                    state=max(states,key=lambda s:s['available_date']);assert state['quality_status']=='available';value=state['analytic_value']
            assert value is not None
            used[cid]={'row':row,'effective_state':state,'value_used':str(value)}
            return Decimal(str(value))
        get_value.zero_evidence={json.dumps(e,sort_keys=True) for e in zero_records
            if e['company_id']==r['company_id'] and e.get('source')}
        check={k:r[k] for k in K+['value','value_decimal','knowledge_date','reasons','formula','hypothesis_dependent','hypotheses_json','calculation_warnings','sample_strata']}
        node=json.loads(r['calculation_json']);check['calculation']=node
        if r['value'] is None:
            assert r['reasons'];check['verification']='restricao_preservada_com_motivo'
            check['sources']=[origins[i] for i in r['canonical_components'] if i in origins]
        else:
            try:
                got=evaluate(node,get_value);expected=Decimal(r['value_decimal'])
                if abs(got-expected)>Decimal('0.00000001'):raise AssertionError((r['company_id'],r['reference_date'],r['variable'],got,expected))
                check.update(verification='aritmetica_decimal_reproduzida',independent_value=str(got))
            except ValueError as exc:
                check.update(verification='avaliador_independente_sem_suporte',limitation=str(exc))
            check['sources']=list(used.values())
        check['compatibility_conclusion']='hipotese_nao_comprovada_por_aritmetica' if r['hypothesis_dependent'] else 'consultar_classe_de_evidencia'
        checks.append(check)
    dump(out/'amostra_calculos.json',checks)
    summary=pl.DataFrame([{k:c.get(k) for k in K+['sample_strata','value','independent_value','verification','limitation','hypothesis_dependent','compatibility_conclusion']} for c in checks],infer_schema_length=None)
    summary.write_parquet(out/'amostra_resumo.parquet');(out/'amostra_resumo.csv').write_bytes(export_bytes(summary,'csv'))
    risks=[]
    for check in checks:
        if check['verification']!='aritmetica_decimal_reproduzida' or not any('magnitude' in s or 'negative_Q4' in s for s in check['sample_strata']):
            continue
        used_values={s['row']['canonical_id']:Decimal(s['value_used']) for s in check['sources']}
        def source_value(cid):return used_values[cid]
        source_value.zero_evidence={json.dumps(e,sort_keys=True) for e in zero_records if e['company_id']==check['company_id'] and e.get('source')}
        r={k:check[k] for k in K+['value','verification','compatibility_conclusion']};node=check['calculation']
        if 'numerator' in node:
            r['numerator']=str(evaluate(node['numerator'],source_value));r['denominator']=str(evaluate(node['denominator'],source_value))
        risks.append(r)
    if risks:
        frame=pl.DataFrame(risks,infer_schema_length=None);frame.write_parquet(out/'riscos_amostra.parquet');(out/'riscos_amostra.csv').write_bytes(export_bytes(frame,'csv'))
    # A bounded independent CSV check. No parser productive helper is called.
    leaves={}
    for c in checks:
        if c['verification']!='aritmetica_decimal_reproduzida':continue
        for source in c['sources']:
            if len(leaves)<24:leaves[source['row']['canonical_id']]=source['row']
    for c in checks:
        if c['verification']=='aritmetica_decimal_reproduzida' and c['company_id'] in plan.get('original_csv_extra_companies',[]):
            for source in c['sources']:leaves[source['row']['canonical_id']]=source['row']
    groups={}
    for r in leaves.values():groups.setdefault((r['source_file'],r['source_csv']),[]).append(r)
    csvchecks=[]
    for (archive,member),rows in groups.items():
        files=list(Path('data/research/round3/raw').glob(archive))+list(Path('data/raw/cvm').glob('*/'+archive))
        if not files:
            csvchecks.append({'archive':archive,'member':member,'status':'local_archive_missing'});continue
        def key(r,israw=False):
            if israw:return (r['CD_CVM'].zfill(6),r['DT_REFER'],int(r['VERSAO']),r['CD_CONTA'],r.get('DT_INI_EXERC') or None,r.get('DT_FIM_EXERC') or None,r.get('ORDEM_EXERC'))
            return (str(r['cd_cvm']).zfill(6),r['reference_date'],r['filing_version'],r['account_code'],r['start_date'],r['end_date'],r['exercise_order'])
        wanted={key(r):r for r in rows};found={k:[] for k in wanted}
        with zipfile.ZipFile(files[0]) as z:
            for row in csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'):
                k=key(row,True)
                if k in wanted:found[k].append(row)
        digest=sha(files[0])
        for k,r in wanted.items():
            assert found[k],(archive,member,k)
            values={Decimal(x['VL_CONTA'].replace(',','.')) for x in found[k]}
            assert values=={r['value_original_canonical']},(k,values,r['value_original_canonical'])
            csvchecks.append({'canonical_id':r['canonical_id'],'archive':str(files[0]),'sha256':digest,'member':member,'key':k,
                'value_original':str(r['value_original_canonical']),'rows':found[k],'status':'original_csv_matched'})
    dump(out/'amostra_csv_original.json',csvchecks)
    dump(out/'sampling_validation.json',{'seed':plan['seed'],'cells':len(checks),'companies':summary['company_id'].n_unique(),
        'results':summary.group_by('verification').len().to_dicts(),'csv_checks':len(csvchecks),'arithmetic_is_not_compatibility_proof':True})
    print(summary.group_by('verification').len(),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config');verify(p.parse_args().config)
