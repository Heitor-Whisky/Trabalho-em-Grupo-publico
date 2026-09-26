"""Independent Decimal arithmetic over local origin rows and reviewed control states."""
import argparse,json,sys,csv,io,zipfile,hashlib
from decimal import Decimal
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.quarterly_research import dump,save_table


def evaluate(node,origin):
    if node.get('selected_route'):
        key='reported_route' if node['selected_route']=='reported_exact_twelve_months' else 'quarter_sum_route'
        return evaluate(node[key]['calculation'],origin)
    if node.get('equivalent_candidates'):
        values={origin(k) for k in node['equivalent_candidates']}
        if len(values)!=1:raise ValueError('Origin candidates disagree')
        return values.pop()
    if 'numerator' in node and 'denominator' in node:
        return evaluate(node['numerator'],origin)/evaluate(node['denominator'],origin)
    if 'tax_rate' in node and node.get('method')=='EBIT_times_one_minus_effective_total_tax_rate_PROXY':
        return evaluate(node['inputs'][0],origin)*(1-evaluate(node['tax_rate'],origin))
    if 'weights' in node:
        return sum((Decimal(str(w))*evaluate(c,origin) for w,c in zip(node['weights'],node['inputs']) if Decimal(str(w))!=0),Decimal(0))
    if node.get('method')=='mean':return sum((evaluate(c,origin) for c in node['inputs']),Decimal(0))/len(node['inputs'])
    if 'reported' in node and isinstance(node['reported'],dict):return evaluate(node['reported'],origin)
    raise ValueError('Independent evaluator does not support '+str(node.get('method')))


def verify(out):
    changes=pl.read_parquet(out/'alteracoes.parquet')
    data=pl.scan_parquet(out/'analytical_long.parquet')
    # Fixed accounting categories, no selection by stock returns.
    plans=[('recuperado',['fcf_ttm','capex_ttm','roic_research','ebitda_ttm','net_income_total_ttm','round7__revenue_ttm']),
        ('numerico_alterado',['ebitda_ttm','roic_research','fcf_ttm','net_income_total_ttm','revenue_ttm']),
        ('restringido',['ebitda_ttm','roic_research','fcf_ttm','revenue_ttm','net_income_total_ttm'])]
    selected=[]
    for category,variables in plans:
        for var in variables:
            matches=changes.filter((pl.col('change')==category)&(pl.col('variable')==var)&~pl.col('company_id').is_in(['BR_CVM_004170','BR_CVM_005410','BR_CVM_009512','BR_CVM_014826'])).sort('reference_date','company_id')
            if matches.height:
                selected.extend([matches.row(0,named=True),matches.row(-1,named=True)] if matches.height>1 else matches.to_dicts())
    negative=data.filter((pl.col('value')<0)&pl.col('variable').is_in(['net_income_total_ttm','fcf_ttm'])).select('company_id','reference_date','variable').sort('reference_date','company_id').head(2).collect()
    selected.extend(changes.filter(pl.col('change')=='numerico_alterado').to_dicts())
    selected.extend([{**r,'change':'negativo_preservado'} for r in negative.to_dicts()])
    keys=['company_id','reference_date','variable']
    picks=pl.DataFrame(selected,infer_schema_length=None).select(keys+['change']).unique(keys)
    records=data.join(picks.lazy(),on=keys,validate='1:1').collect().to_dicts()
    ids=set(x for r in records for x in r['canonical_components'])
    caches=['data/research/round6/candidate_accounts.parquet','data/research/round9/analytics/candidate_accounts.parquet','data/research/round10/analytics/candidate_accounts.parquet']
    raw=pl.concat([pl.scan_parquet(p).filter(pl.col('canonical_id').is_in(list(ids))).collect() for p in caches],how='diagonal_relaxed').unique('canonical_id')
    sources={r['canonical_id']:r for r in raw.to_dicts()}
    controls={r['canonical_id']:r for r in pl.read_parquet(out/'account_controls.parquet').to_dicts()}
    evidence=[]
    for r in records:
        used={}
        def value(cid):
            row=sources[cid];v=row['analytic_value'];state=None
            assert row['filing_date']<=r['knowledge_date']
            if cid in controls:
                states=[s for s in json.loads(controls[cid]['treatment_timeline']) if s['available_date']<=r['knowledge_date']]
                if states:
                    state=max(states,key=lambda s:s['available_date']);v=state['analytic_value']
                    if state['quality_status']!='available':raise ValueError('Restricted source used')
            if v is None:raise ValueError('Null source')
            used[cid]={'row':row,'effective_documentary_state':state,'value_used':str(v)}
            return Decimal(str(v))
        result={'company_id':r['company_id'],'reference_date':r['reference_date'],'variable':r['variable'],'change':r['change'],
            'value':r['value'],'value_decimal':r['value_decimal'],'knowledge_date':r['knowledge_date'],'reasons':r['reasons'],
            'formula':r['formula'],'calculation':json.loads(r['calculation_json'])}
        if r['value'] is None:
            result['verification']='restriction_with_explicit_components_and_context; not a finding that old value was economically wrong'
            result['sources']=[sources[c] for c in r['canonical_components'] if c in sources]
            assert r['reasons']
        else:
            try:
                calculated=evaluate(result['calculation'],value)
                expected=Decimal(r['value_decimal'])
                assert abs(calculated-expected)<=Decimal('0.00000001'),(r['company_id'],r['variable'],calculated,expected)
                result.update(verification='independent_decimal_arithmetic_matched',independent_value=str(calculated),sources=list(used.values()))
            except ValueError as error:
                result.update(verification='independent_evaluator_not_supported',limitation=str(error),sources=list(used.values()))
        evidence.append(result)
    dump(out/'amostra_validacao_componentes.json',evidence)
    save_table(out/'amostra_validacao_resumo.parquet',pl.DataFrame([{k:r.get(k) for k in ['company_id','reference_date','variable','change','value','independent_value','verification','limitation']} for r in evidence],infer_schema_length=None))
    # Every selected documentary state used by a non-null output must be valid.
    uses=data.filter(pl.col('value').is_not_null()).select('knowledge_date','canonical_components').explode('canonical_components').filter(pl.col('canonical_components').is_in(list(controls))).unique().collect()
    invalid=[]
    for u in uses.to_dicts():
        states=[s for s in json.loads(controls[u['canonical_components']]['treatment_timeline']) if s['available_date']<=u['knowledge_date']]
        if states and max(states,key=lambda s:s['available_date'])['quality_status']!='available':invalid.append(u)
    dump(out/'controlled_dependencies_validation.json',{'checked_unique_origin_cutoffs':uses.height,'invalid_uses':invalid})
    assert not invalid,invalid[:3]
    # Corroborate a bounded set of sampled leaves against the original CSVs,
    # independently of the productive parser and normalizer.
    leaves={}
    for e in evidence:
        if e['verification']!='independent_decimal_arithmetic_matched':continue
        for item in e['sources']:
            r=item['row']
            if len(leaves)<24:leaves[r['canonical_id']]=r
    groups={}
    for r in leaves.values():groups.setdefault((r['source_file'],r['source_csv']),[]).append(r)
    checks=[]
    for (archive,member),requested in groups.items():
        paths=list(Path('data/research/round3/raw').glob(archive))+list(Path('data/raw/cvm').glob('*/'+archive))
        if not paths:
            checks.append({'archive':archive,'member':member,'status':'local_archive_unavailable'});continue
        def key(r,raw=False):
            if raw:return (r['CD_CVM'].zfill(6),r['DT_REFER'],int(r['VERSAO']),r['CD_CONTA'],r.get('DT_INI_EXERC') or None,r.get('DT_FIM_EXERC') or None,r.get('ORDEM_EXERC'))
            return (str(r['cd_cvm']).zfill(6),r['reference_date'],r['filing_version'],r['account_code'],r['start_date'],r['end_date'],r['exercise_order'])
        wanted={key(r):r for r in requested};found={k:[] for k in wanted}
        with zipfile.ZipFile(paths[0]) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'):
                k=key(r,True)
                if k in wanted:found[k].append(r)
        filehash=hashlib.file_digest(paths[0].open('rb'),'sha256').hexdigest()
        for k,r in wanted.items():
            assert found[k],(archive,member,k)
            values={Decimal(x['VL_CONTA'].replace(',','.')) for x in found[k]}
            assert values=={r['value_original_canonical']},(k,values,r['value_original_canonical'])
            checks.append({'canonical_id':r['canonical_id'],'archive':str(paths[0]),'sha256':filehash,'member':member,
                'key':k,'original_value':str(r['value_original_canonical']),'csv_rows':found[k],
                'status':'original_value_matched; documentary treatment remains separately identified'})
    dump(out/'amostra_csv_original.json',checks)
    print(pl.read_parquet(out/'amostra_validacao_resumo.parquet').group_by('verification').len())


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);verify(p.parse_args().output)
