"""Reproducible local coverage diagnostics and preservation seal for this audit."""
from pathlib import Path
import collections,calendar,hashlib,json,subprocess
import polars as pl
O=Path('data/audits/revisao_cobertura_ttm_ebitda_20260917')
V5=Path('data/exports/mestrado_20260916_200025/painel_candidato_v5')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def seal():
    f=pl.read_parquet(O/'basic/full_fundamentals.parquet').filter((pl.col('variable')=='revenue_ttm')&~pl.col('reference_date').str.ends_with('12-31'))
    routes=[]
    for r in f.to_dicts():
        a=json.loads(r['calculation_json'])['accumulated_route'];c=a['calculation'];basis=c.get('accounting_basis',{})
        routes.append({'company_id':r['company_id'],'reference_date':r['reference_date'],'all_three_values_present':all(x is not None for x in c['component_values']),
            'values':c['component_values'],'component_periods':json.dumps(c['component_periods']),'component_origins':json.dumps(c['component_origins']),
            'basis_status':basis.get('status'),'route_reasons':a['reasons'],'route_value':a['value']})
    pl.DataFrame(routes).write_parquet(O/'intermediate_ttm_route_diagnostic.parquet')
    v=pl.scan_parquet(V5/'analytical_long.parquet').filter(pl.col('variable').is_in(['revenue_ttm','ebitda_ttm','ebitda_quarter'])).select('company_id','reference_date','variable','value','reasons').collect()
    v.write_parquet(O/'v5_target_diagnostic.parquet')
    v.filter(pl.col('value').is_null()).explode('reasons').group_by('variable','reasons').len().sort('variable','len',descending=[False,True]).write_csv(O/'v5_root_and_propagated_counts.csv')
    quarters=v.filter(pl.col('variable')=='ebitda_quarter');lookup=collections.defaultdict(list)
    for r in quarters.to_dicts():
        d=r['reference_date'];lookup[(r['company_id'],int(d[:4])*4+(int(d[5:7])-1)//3)].append(r)
    rows=[]
    for r in quarters.to_dicts():
        d=r['reference_date'];cid=r['company_id'];y,m=int(d[:4]),int(d[5:7]);q=y*4+(m-1)//3
        regular=m in (3,6,9,12) and int(d[8:])==calendar.monthrange(y,m)[1]
        ambiguous=not regular or any(len(lookup.get((cid,q-i),[]))>1 for i in range(4))
        n=None if ambiguous else sum(len(lookup.get((cid,q-i),[]))==1 and lookup[(cid,q-i)][0]['value'] is not None for i in range(4))
        rows.append({'company_id':cid,'reference_date':d,'available_quarter_observations':n,'status':'period_ambiguous_or_irregular' if ambiguous else 'availability_only_different_cutoffs_not_sum_authorization'})
    pl.DataFrame(rows).write_parquet(O/'quarter_sequence_availability_only.parquet')
    scope=json.loads((O/'company_scope_evidence.json').read_text(encoding='utf8'));flat=[]
    names={r['company_id']:r['name'] for r in pl.read_parquet(V5/'empresas_277.parquet').to_dicts()}
    for r in scope:
        values={k:v['value'] for k,v in r['components'].items()}
        flat.append({'company_id':r['company_id'],'name':names[r['company_id']],'reference_date':r['reference_date'],'document':r['document_key'],
            'filing_date':r['filing_date'],**values,'dda_validated':r['dda_validated_value'],'restriction':'; '.join(r['scope_restrictions'])})
    pl.DataFrame(flat).write_csv(O/'company_scope_summary.csv')
    protected=json.loads((O/'protected_before.json').read_text(encoding='utf8'));changed=[p for p,h in protected.items() if sha(p)!=h]
    assert not changed,changed
    dump(O/'preservation_after.json',{'checked_files':len(protected),'changed_protected_files':changed,'v4_v5_preserved':True})
    (O/'git_after.txt').write_text(subprocess.run(['git','status','--short'],capture_output=True,text=True).stdout,encoding='utf8')
    manifest={'scope':'eight companies; 80 observations; no universe regeneration','frozen_selection':277,'protected_files':len(protected),
        'code':{str(p):sha(p) for p in [*Path('marketdata/analytics').glob('*.py'),*Path('marketdata/exporting').glob('*.py'),Path('scripts/review_coverage_pilot.py'),Path('scripts/validate_coverage_evidence.py'),Path('scripts/build_readable_indicator_catalog.py'),Path(__file__)]},
        'outputs':{str(p.relative_to(O)):sha(p) for p in O.rglob('*') if p.is_file() and p.name not in {'manifest_review.json','seal.log'} and 'original_code' not in p.parts},
        'tests':{'final_executed':141,'final_passed':141,'final_failed':0,'earlier_new_tests_failed':2,'earlier_failures':'test assumptions corrected; see tests_new.log','not_executed':'full 277 regeneration; new panel; visual Streamlit browser; complete public disclosure audit'},
        'independent':{'raw_csv_checks':133,'recovered_cells':19,'company_periods':12,'companies':8},
        'network':'Two new PDF disk-download attempts blocked (WinError 10051/10013); official web tool consultation succeeded; existing PDFs read locally',
        'methodological_proposals_applied':False,'panel_promoted':False}
    dump(O/'manifest_review.json',manifest);print(json.dumps({'preserved_files':len(protected),'output_files':len(manifest['outputs'])}))

if __name__=='__main__':seal()
