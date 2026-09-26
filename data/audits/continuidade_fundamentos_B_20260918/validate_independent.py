"""Independent audit: stdlib CSV/ZIP/Decimal and original PDF bytes, no production parser.

Run after B_final_continuity/analytical_long.parquet exists. --run permits a labelled
pilot rehearsal; it cannot be mistaken for validation of the final universe.
Arithmetic agreement is not evidence of accounting comparability.
"""
from pathlib import Path
import argparse, csv, io, json, hashlib, random, re, zipfile
from decimal import Decimal
from collections import defaultdict
import polars as pl

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
BASE = ROOT / 'data/audits/fundamentos_abrangente_B_20260918/B_final_windows'
KEY = ['company_id', 'reference_date', 'variable']
SEED = 20260919
DEC = Decimal

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''): h.update(chunk)
    return h.hexdigest()

def chosen(node):
    if not isinstance(node, dict): raise ValueError('not_a_calculation_object')
    if 'selected_route' in node:
        routes = [v for k, v in node.items() if k.endswith('_route') and isinstance(v, dict)
                  and v.get('formula') == node['selected_route']]
        if not routes and node['selected_route']=='reported_exact_twelve_months':
            direct=node.get('reported_route',{})
            if direct.get('formula')=='reported': routes=[direct]
        if len(routes) != 1: raise ValueError('selected_route_not_unique:' + str(node['selected_route']))
        return chosen(routes[0]['calculation'])
    if 'reported' in node and 'rejected_derivation' in node: return chosen(node['reported'])
    if 'calculation' in node: return chosen(node['calculation'])
    return node

def source_ids(node):
    node = chosen(node)
    if 'equivalent_candidates' in node: return set(node['equivalent_candidates'])
    if 'inputs' in node:
        return set().union(*(source_ids(v) for v,w in zip(node['inputs'],node.get('weights',[1]*len(node['inputs']))) if DEC(str(w)) != 0))
    if 'numerator' in node and 'denominator' in node:
        return source_ids(node['numerator']) | source_ids(node['denominator'])
    raise ValueError('unsupported_arithmetic_node:' + str(node.get('method', list(node))))

def evaluate(node, values):
    node = chosen(node)
    if 'equivalent_candidates' in node:
        vals = {values[k] for k in node['equivalent_candidates']}
        if len(vals) != 1: raise ValueError('nonidentical_reported_candidates_need_precision_review')
        return next(iter(vals))
    if 'inputs' in node:
        weights = node.get('weights')
        if weights is None and node.get('method')=='mean' and len(node['inputs'])==2:
            return (evaluate(node['inputs'][0],values)+evaluate(node['inputs'][1],values))/DEC(2)
        if weights is None: raise ValueError('no_explicit_arithmetic_weights')
        return sum((DEC(str(w))*evaluate(v, values) for v,w in zip(node['inputs'],weights) if DEC(str(w)) != 0), DEC(0))
    if 'numerator' in node and 'denominator' in node:
        den = evaluate(node['denominator'], values)
        if den == 0: raise ValueError('zero_denominator')
        return evaluate(node['numerator'],values)/den
    raise ValueError('unsupported_arithmetic_node')

def csv_key(row):
    return (str(int(row['CD_CVM'])), row['DT_REFER'], int(row['VERSAO']),
            row['CD_CONTA'], row.get('DT_INI_EXERC') or None, row['DT_FIM_EXERC'],
            row['ORDEM_EXERC'], row['MOEDA'], row['ESCALA_MOEDA'])

def canonical_key(row):
    return (str(int(row['cd_cvm'])),row['reference_date'],int(row['filing_version']),
            row['account_code'],row['start_date'] or None,row['end_date'],
            row['exercise_order'],row['currency'],row['scale'])

def load_original_csv(canonical):
    groups = defaultdict(list)
    for row in canonical.values(): groups[(row['source_file'],row['source_csv'])].append(row)
    values, evidence = {}, []
    hashes = {}
    for (archive,member), rows in sorted(groups.items()):
        path = ROOT/'data/research/round3/raw'/archive
        if not path.exists():
            candidates = list((ROOT/'data/raw/cvm').rglob(archive)) + list((ROOT/'data/research/round5').rglob(archive))
            if len(candidates) != 1: raise FileNotFoundError(archive)
            path = candidates[0]
        if archive not in hashes: hashes[archive] = digest(path)
        requested = defaultdict(list)
        for r in rows: requested[int(r['source_row'])].append(r)
        with zipfile.ZipFile(path) as z:
            # Reading the exact member through EOF checks that member's ZIP CRC.
            with z.open(member) as stream:
                reader = csv.DictReader(io.TextIOWrapper(stream,encoding='latin1'),delimiter=';',quoting=csv.QUOTE_NONE)
                for physical_line, raw in enumerate(reader,start=2):
                    if physical_line not in requested: continue
                    raw = {k: (v.strip('"') if isinstance(v, str) else v) for k, v in raw.items()}
                    for r in requested[physical_line]:
                        same_key = csv_key(raw)==canonical_key(r)
                        same_hash = hashes[archive]==r['source_sha256']
                        scope_label=raw.get('GRUPO_DFP') or raw.get('GRUPO_ITR') or ''
                        expected_scope='Consolidado' if r['consolidated'] else 'Individual'
                        same_scope=expected_scope.casefold() in scope_label.casefold()
                        same_cnpj=re.sub(r'\D','',raw['CNPJ_CIA'])==re.sub(r'\D','',r['cnpj'])
                        assert same_key, (r['canonical_id'], physical_line, csv_key(raw),canonical_key(r))
                        assert same_hash, ('archive_changed',archive)
                        assert same_scope and same_cnpj, ('scope_or_identity',r['canonical_id'],scope_label)
                        original = DEC(raw['VL_CONTA'])
                        factor = {'MIL':DEC(1000),'UNIDADE':DEC(1)}.get(raw['ESCALA_MOEDA'])
                        if factor is None: raise ValueError('unhandled_original_scale:'+raw['ESCALA_MOEDA'])
                        normalized = original*factor
                        values[r['canonical_id']] = normalized
                        evidence.append({'canonical_id':r['canonical_id'],'company_id':r['company_id'],
                            'document_key':r['document_key'],'source_file':str(path.relative_to(ROOT)),
                            'source_csv':member,'source_row':physical_line,'source_sha256':hashes[archive],
                            'key_verified':same_key,'scope_verified':same_scope,'cnpj_verified':same_cnpj,'raw_value':str(original),'scale':raw['ESCALA_MOEDA'],
                            'factor':str(factor),'independent_value':str(normalized),
                            'canonical_original_equal':original==r['value_original_canonical'],
                            'stored_analytic_equal':normalized==r['analytic_value'],
                            'account_code':r['account_code'],'account_name':raw['DS_CONTA'],
                            'start_date':raw.get('DT_INI_EXERC'),'end_date':raw['DT_FIM_EXERC'],
                            'order':raw['ORDEM_EXERC'],'version':int(raw['VERSAO']),
                            'scope':raw.get('GRUPO_DFP') or raw.get('GRUPO_ITR'),
                            'raw_row_json':json.dumps(raw,ensure_ascii=False)})
        missing = set(r['canonical_id'] for r in rows)-values.keys()
        assert not missing, ('source_rows_not_found',member,missing)
        print('CSV independently checked:',archive,member,len(rows),flush=True)
    return values,evidence

def pdf_evidence(docrows):
    import sys
    sys.path.insert(0,str(ROOT/'data/research/round9/pdf_env/Lib/site-packages'))
    import pypdfium2 as pdf
    visual_rows={}
    for visual_path in (OUT/'controls').glob('visual_source_check_*.json'):
        visual=json.loads(visual_path.read_text(encoding='utf8'))
        for row in visual.get('records',[]):
            assert row['documentary_account_id'] not in visual_rows
            visual_rows[row['documentary_account_id']]=(visual,row)
    cache, hashes, vals, output = {}, {}, {}, []
    for r in docrows:
        source=json.loads(r['documentary_source_json']); path=Path(source['local_file'])
        if not path.is_absolute(): path=ROOT/path
        path=Path(str(path).replace('\\\\','\\'))
        if path not in hashes: hashes[path]=digest(path)
        assert hashes[path]==source['sha256'], ('documentary_source_hash',path)
        locator=source['locator']; match=re.search(r'(?:página física|página|PDF físico|p)\s*\.?\s*(\d+)',locator,re.I)
        if not match: raise ValueError('no_document_page:'+locator)
        page=int(match.group(1))
        k=(path,page)
        if k not in cache:
            with pdf.PdfDocument(path) as d: cache[k]=d[page-1].get_textpage().get_text_range()
        original=DEC(str(r['value_original_canonical']))
        token=f'{abs(int(original)):,}'.replace(',','.') if original==original.to_integral() else str(abs(original))
        compact=re.sub(r'\s+','',cache[k])
        present=token in compact or token.replace('.',',') in compact
        visual_verified=False
        if r['documentary_account_id'] in visual_rows:
            visual,vr=visual_rows[r['documentary_account_id']]
            visual_verified=(hashes[path]==visual['source_sha256'] and page==visual['page']
                and r['document_key']==visual['document_key']
                and r['start_date']==visual['window_start'] and r['end_date']==visual['window_end']
                and r['consolidated']==vr['consolidated'] and r['account_code']==vr['account_code']
                and r['currency']==visual['currency'] and r['scale']==visual['scale']
                and original==DEC(vr['value_original']))
            assert visual_verified,('independent_visual_transcription_mismatch',r['documentary_account_id'])
        # Token presence is corroboration only: exact row/column were visually curated.
        factor=DEC(str(r['factor_to_brl'])); normalized=original*factor
        available=r['quality_status']=='available'
        vals[r['canonical_id']]=normalized
        output.append({'canonical_id':r['canonical_id'],'documentary_account_id':r['documentary_account_id'],
            'company_id':r['company_id'],'document_key':r['document_key'],'source_file':str(path.relative_to(ROOT)),
            'source_sha256':hashes[path],'page':page,'locator':locator,'original_token':token,
            'original_value':str(original),'factor':str(factor),'independent_value':str(normalized),
            'value_present_on_original_page':present or visual_verified,
            'textual_value_found':present,'independent_visual_value_verified':visual_verified,
            'catalog_normalization_equal':normalized==r['analytic_value'] if available else None,
            'analytical_quality_status':r['quality_status'],
            'analytical_restriction_preserved':r['analytic_value'] is None if not available else None,
            'catalog_treatment_consistent':(normalized==r['analytic_value']) if available else r['analytic_value'] is None,
            'available_date':r['available_date'],'window_start':r['start_date'],'window_end':r['end_date'],
            'method_limit':'Original PDF hash/text verified; exact row/column and scope rely on preserved prior visual documentary review.'})
    return vals,output

def historical_document_availability(docrows):
    """Confirm supplemented original versions against original CVM metadata CSV.

    This is deliberately independent of DocumentaryAccounts.augment_documents.
    The annex provides the account, while the original metadata establishes the
    protocol/version and receipt date used to admit that account at a cutoff.
    """
    path=OUT/'controls/historical_cfo_document_metadata.json'
    records=json.loads(path.read_text(encoding='utf8'))
    result=[]
    for r in records:
        archive=ROOT/r['source_metadata_archive']
        assert digest(archive)==r['source_sha256'],('metadata_archive_changed',archive)
        with zipfile.ZipFile(archive) as z:
            with z.open(r['source_csv']) as stream:
                rows=csv.DictReader(io.TextIOWrapper(stream,encoding='latin1'),delimiter=';')
                original=next(raw for n,raw in enumerate(rows,start=2) if n==r['source_row'])
        assert original==r['original_metadata'],('metadata_row_changed',r['document_key'])
        package=ROOT/r['historical_package']
        assert digest(package)==r['historical_package_sha256'],('historical_package_changed',package)
        applicable=[x for x in docrows if x['document_key']==r['document_key']]
        assert applicable,('historical_document_not_in_catalog',r['document_key'])
        for a in applicable:
            same=(a['available_date']==original['DT_RECEB'] and
                  int(a['filing_version'])==int(original['VERSAO']) and
                  a['document_id']==original['ID_DOC'] and
                  re.sub(r'\D','',a['cnpj'])==re.sub(r'\D','',original['CNPJ_CIA']))
            assert same,('historical_account_metadata_mismatch',a['canonical_id'])
            result.append({'canonical_id':a['canonical_id'],'document_key':r['document_key'],
                'available_date':original['DT_RECEB'],'source_file':str(archive.relative_to(ROOT)),
                'source_csv':r['source_csv'],'source_row':r['source_row'],
                'source_sha256':r['source_sha256'],'historical_package_sha256':r['historical_package_sha256'],
                'passed':True,'original_metadata_json':json.dumps(original,ensure_ascii=False)})
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--run',type=Path,default=OUT/'B_final_continuity')
    ap.add_argument('--documentary-accounts',type=Path,default=OUT/'documentary_accounts_complete.parquet')
    ap.add_argument('--output',type=Path,default=OUT/'independent_validation');args=ap.parse_args()
    if not (args.run/'analytical_long.parquet').exists():
        raise SystemExit('Final analytical_long not yet available; run after processing/packaging. No validation claimed.')
    args.output.mkdir(exist_ok=True)
    new=pl.scan_parquet(args.run/'analytical_long.parquet');old=pl.scan_parquet(BASE/'analytical_long.parquet')
    diff=new.select(KEY+['value']).join(old.select(KEY+['value']),on=KEY,suffix='_old',validate='1:1').collect()
    added=diff.filter(pl.col('value').is_not_null()&(pl.col('value_old').is_null()|(pl.col('value')!=pl.col('value_old'))))
    targets=set()
    for f in ['petro_2012_independent.csv','petro_2017_cfo_independent.csv']:
        for r in pl.read_csv(OUT/'controls'/f).to_dicts():
            targets.add((r['company_id'],r.get('date',r.get('reference_date')),r['variable']))
    targets.update(('BR_CVM_004170','2021-12-31',v) for v in ['revenue_quarter','net_income_total_quarter','net_income_owners_quarter'])
    targets.update(('BR_CVM_021393','2021-03-31',v) for v in ['net_income_total_quarter','net_income_owners_quarter'])
    targets.update(('BR_CVM_021393','2021-03-31',v) for v in ['assets','cash','equity_total'])
    targets.update(('BR_CVM_025569','2020-09-30',v) for v in ['assets','equity_total'])
    targets.add(('BR_CVM_005258','2016-09-30','revenue_ttm'))
    targets.add(('BR_CVM_003204','2022-12-31','cash'))
    targets.add(('BR_CVM_005410','2018-06-30','cfo_quarter'))
    targets.add(('BR_CVM_004170','2019-09-30','cfo_quarter'))
    # Fiscal accumulations: keep explicit dates and verify the original CSV
    # operands independently, not just the new engine's subtraction.
    for day in ['2011-12-31','2012-03-31','2013-12-31','2014-03-31']:
        targets.update(('BR_CVM_020036',day,v) for v in ['revenue_quarter','net_income_total_quarter'])
    # Deliberately include precision cases and source-preserving stocks independently of random sample.
    targets.update(('BR_CVM_009512',d,'cfo_quarter') for d in ['2014-06-30','2014-09-30','2014-12-31','2015-06-30'])
    for cid,day in [('BR_CVM_021148','2023-03-31'),('BR_CVM_025550','2021-12-31')]:
        targets.update((cid,day,v) for v in ['revenue_quarter','net_income_total_quarter','assets','equity_total'])
    metadata=pl.read_parquet(ROOT/'data/audits/correcao_fundamentos_B_20260918/metadata/dicionario.parquet')
    aliases=metadata.filter(pl.col('alias_of').fill_null('')!='')['technical'].to_list()
    pool=sorted(tuple(r[k] for k in KEY) for r in added.filter(~pl.col('variable').is_in(aliases)&(pl.col('variable').str.contains('(_quarter|_ttm)$')|pl.col('variable').is_in(['assets','cash','equity_total']))).to_dicts())
    rng=random.Random(SEED); targets.update(rng.sample(pool,min(32,len(pool))))
    wanted=pl.DataFrame(sorted(targets),schema=KEY,orient='row')
    selected=new.join(wanted.lazy(),on=KEY,how='semi').select(KEY+['value','value_decimal','knowledge_date','observation_document','formula','calculation_json']).collect().to_dicts()
    allids=set(); unsupported=[]
    for r in selected:
        try: allids|=source_ids(json.loads(r['calculation_json']))
        except (ValueError,KeyError,TypeError) as exc: unsupported.append({'company_id':r['company_id'],'reference_date':r['reference_date'],'variable':r['variable'],'reason':str(exc)})
    precision=json.loads((OUT/'controls/precision_controls_addendum_proposed.json').read_text(encoding='utf8'))
    allids.update(precision)
    for rec in precision.values(): allids.update(c['canonical_id'] for c in rec.get('rounding_components',[]))
    # Independently reconcile CELGPAR net profit with the correct financial-template codes.
    extra=pl.scan_parquet(ROOT/'data/research/round6/candidate_accounts.parquet').filter((pl.col('document_id')=='104589')&pl.col('consolidated')&(pl.col('exercise_order')=='ÚLTIMO')&pl.col('account_code').is_in(['3.05','3.06','3.11','3.11.01'])).collect()
    allids.update(extra['canonical_id'])
    canonical=pl.scan_parquet(ROOT/'data/research/round6/candidate_accounts.parquet').filter(pl.col('canonical_id').is_in(sorted(allids))).collect()
    idx={r['canonical_id']:r for r in canonical.to_dicts()}
    missing=allids-set(idx)-set(k for k in allids if k.startswith('documentary:'))
    if missing:
        additional=pl.scan_parquet(ROOT/'data/research/round5/canonical/*.parquet').filter(pl.col('canonical_id').is_in(sorted(missing))).collect()
        for r in additional.to_dicts():
            r['document_key']='|'.join([r['company_id'],r['document_type'],r['reference_date'],str(r['filing_version']),r['document_id']])
            idx[r['canonical_id']]=r
    values,raw_evidence=load_original_csv(idx)
    docrows=pl.read_parquet(args.documentary_accounts).to_dicts()
    docvalues,doc_evidence=pdf_evidence(docrows);values.update(docvalues)
    historical_metadata=historical_document_availability(docrows)
    documentary_not_corroborated={x['canonical_id'] for x in doc_evidence if not x['value_present_on_original_page']}
    results=[]
    for r in selected:
        row={k:r[k] for k in KEY};row.update(observation_document=r['observation_document'],knowledge_date=r['knowledge_date'],
            production_value=None if r['value'] is None else str(r.get('value_decimal') or r['value']),formula=r['formula'])
        try:
            ids=source_ids(json.loads(r['calculation_json']))
            row['sources']=sorted(ids);computed=evaluate(json.loads(r['calculation_json']),values)
            row['independent_value']=str(computed)
            known=[idx[k]['filing_date'] if k in idx else next(x['available_date'] for x in docrows if x['canonical_id']==k) for k in ids]
            row['all_sources_at_cutoff']=all(d<=r['knowledge_date'] for d in known)
            if r['value'] is None:row['result']='restricted_value_not_approved_by_arithmetic'
            else:
                difference=abs(computed-DEC(row['production_value']));row['difference']=str(difference)
                # Decimal representation allowance only; not accounting tolerance.
                tol=DEC('0.000001') if abs(computed)>1 else DEC('0.000000000001')
                row['result']='passed' if difference<=tol and row['all_sources_at_cutoff'] else 'failed'
                if row['result']=='passed' and ids&documentary_not_corroborated:
                    row['result']='arithmetic_pass_source_page_not_corroborated'
        except (ValueError,KeyError,TypeError,StopIteration) as exc:
            row['result']='not_executed_unsupported_audit_route';row['error']=str(exc)
        results.append(row)
    recon={r['account_code']:values[r['canonical_id']] for r in extra.to_dicts()}
    # 3.06 is not in the old reduced candidate table; locate it in the ORIGINAL
    # complete CSV rather than inferring zero or consulting a derived account.
    celg=extra.to_dicts()[0]
    path=ROOT/'data/research/round3/raw'/celg['source_file']
    with zipfile.ZipFile(path) as z:
        with z.open(celg['source_csv']) as stream:
            for line,raw in enumerate(csv.DictReader(io.TextIOWrapper(stream,encoding='latin1'),delimiter=';'),start=2):
                if (str(int(raw['CD_CVM']))=='21393' and raw['DT_REFER']=='2021-03-31'
                    and int(raw['VERSAO'])==3 and raw['CD_CONTA']=='3.06'
                    and raw['DT_INI_EXERC']=='2021-01-01' and raw['DT_FIM_EXERC']=='2021-03-31'
                    and raw['ORDEM_EXERC']=='ÚLTIMO'):
                    assert '3.06' not in recon, 'duplicate_tax_row_requires_review'
                    recon['3.06']=DEC(raw['VL_CONTA'])*1000
                    raw_evidence.append({'canonical_id':'independent_csv:CELGPAR104589:3.06','company_id':'BR_CVM_021393',
                        'document_key':celg['document_key'],'source_file':str(path.relative_to(ROOT)),
                        'source_csv':celg['source_csv'],'source_row':line,'source_sha256':celg['source_sha256'],
                        'key_verified':True,'raw_value':raw['VL_CONTA'],'scale':raw['ESCALA_MOEDA'],
                        'factor':'1000','independent_value':str(recon['3.06']),'account_code':'3.06',
                        'account_name':raw['DS_CONTA'],'start_date':raw['DT_INI_EXERC'],'end_date':raw['DT_FIM_EXERC'],
                        'order':raw['ORDEM_EXERC'],'version':3,'raw_row_json':json.dumps(raw,ensure_ascii=False)})
    checks=[{'check':'CELGPAR_total=pretax+tax','value':str(recon['3.05']+recon['3.06']),'reported':str(recon['3.11']),
             'passed':recon['3.05']+recon['3.06']==recon['3.11']},
            {'check':'CELGPAR_owners_explicitly_reported','value':str(recon['3.11.01']),'reported':'43378000','passed':recon['3.11.01']==DEC('43378000')}]
    controls=new.filter((pl.col('company_id')=='BR_CVM_014826')&(((pl.col('reference_date')=='2022-12-31')&pl.col('variable').is_in(['revenue_quarter','ebit_quarter']))|((pl.col('reference_date')=='2023-09-30')&(pl.col('variable')=='revenue_growth_ttm')))).select(KEY+['value']).collect()
    for r in controls.to_dicts():
        checks.append({'check':'GPA_known_negative_control:'+r['reference_date']+':'+r['variable'],
                       'value':None if r['value'] is None else str(r['value']),'reported':'null_expected','passed':r['value'] is None})
    for cid in precision:
        rec=precision[cid]
        if rec.get('rounding_components'):
            independent=sum((values[x['canonical_id']]*DEC(str(x.get('weight',1))) for x in rec['rounding_components']),DEC(0))
            checks.append({'check':'precision_printed_components:'+cid,'value':str(independent),'reported':str(values[cid]),'passed':independent==values[cid]})
    for name,rows in [('raw_csv_evidence',raw_evidence),('documentary_pdf_evidence',doc_evidence),('historical_document_metadata',historical_metadata),('calculations',results),('reconciliations',checks)]:
        frame=pl.DataFrame(rows,infer_schema_length=None);frame.write_parquet(args.output/(name+'.parquet'))
        flat=frame.with_columns([pl.col(n).map_elements(lambda v:json.dumps(v.to_list(),ensure_ascii=False),return_dtype=pl.String).alias(n) for n,t in frame.schema.items() if isinstance(t,pl.List)])
        flat.write_csv(args.output/(name+'.csv'))
    summary={'run':str(args.run),'full_universe_run':args.run.resolve()==(OUT/'B_final_continuity').resolve(),'random_seed':SEED,
        'documentary_accounts':str(args.documentary_accounts),'documentary_accounts_sha256':digest(args.documentary_accounts),
        'sampled_calculations':len(results),'raw_csv_rows_verified':len(raw_evidence),'documentary_rows_pdf_checked':len(doc_evidence),
        'results':dict(pl.DataFrame(results).group_by('result').len().iter_rows()),
        'failed_reconciliations':sum(not r['passed'] for r in checks),
        'documentary_tokens_not_found':sum(not r['value_present_on_original_page'] for r in doc_evidence),
        'documentary_normalization_mismatches':sum(not r['catalog_treatment_consistent'] for r in doc_evidence),
        'historical_account_availability_checks':len(historical_metadata),
        'script_sha256':digest(Path(__file__)),'limitation':'Arithmetic/source agreement is not proof of comparability. Documentary scope and cutoff approvals remain separately reviewed. No values are changed by this audit.'}
    (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    (args.output/'LEIA_ME_VERIFICACAO_INDEPENDENTE.md').write_text(
        '# Verificação independente de origens e aritmética\n\n'
        +f"Execução examinada: `{args.run}`. Universo final: {summary['full_universe_run']}. Semente: {SEED}.\n\n"
        +f"Foram conferidas {len(raw_evidence)} linhas originais CSV e {len(doc_evidence)} linhas documentais com hash e página. "
        +f"Resultados de {len(results)} cálculos selecionados: `{summary['results']}`.\n\n"
        +'O script não importa o parser nem o motor produtivo. Usa `csv.DictReader`, `zipfile` e `Decimal`; compara identificadores, documento/versão, conta, janela, escopo, moeda e escala antes da normalização. '
        +'Os arquivos `raw_csv_evidence` preservam valores e linhas originais; `calculations` preserva fontes, valores independentes e corte. '
        +'Somente pesos e rotas efetivamente escolhidos participam da reprodução. Alternativas rejeitadas não são utilizadas.\n\n'
        +'Conferência textual de um número na página PDF é corroborativa: identidade da linha/coluna e abrangência têm a revisão visual/documental preservada nos relatórios de origem. '
        +'Não se declara que presença de um número prova o conceito. Igualdade aritmética tampouco prova comparabilidade contábil. '
        +'Rotas não implementadas neste verificador são marcadas não executadas, nunca aprovadas. Um nulo preservado pode ter aritmética possível e continuar legitimamente restrito.\n\n'
        +'Reprodução: `.test_runs/round11_env/Scripts/python.exe -B -X utf8 data/audits/continuidade_fundamentos_B_20260918/validate_independent.py --run '+str(args.run)+' --documentary-accounts '+str(args.documentary_accounts)+' --output '+str(args.output)+'`.\n',encoding='utf8')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    if summary['results'].get('failed',0) or summary['failed_reconciliations'] or summary['documentary_normalization_mismatches']: raise SystemExit(1)

if __name__=='__main__': main()
