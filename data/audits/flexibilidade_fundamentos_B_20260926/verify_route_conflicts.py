"""Independently recompute both sides of new TTM route conflicts from CVM CSVs."""
from pathlib import Path
import importlib.util,json
from decimal import Decimal
import polars as pl
O=Path(__file__).parent
spec=importlib.util.spec_from_file_location('source_auditor',O.parent/'consistencia_mestrado_20260926/independent.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
def main():
    frame=pl.read_parquet(O/'basic_new_restrictions.parquet');nodes=[];ids=set()
    for r in frame.iter_rows(named=True):
        tree=json.loads(r['calculation_json'])
        for name in ['quarter_sum_route','accumulated_route']:
            route=tree.get(name,{})
            if route.get('value') is None:continue
            node=route['calculation'];ids|=h.ids(node)
            nodes.append({k:r[k] for k in ['company_id','reference_date','variable']}|{'route':name,'value':route['value'],'node':node})
    source=pl.scan_parquet('data/research/round5/canonical/*.parquet').filter(pl.col('canonical_id').is_in(sorted(ids))).collect()
    index={}
    for r in source.iter_rows(named=True):
        r['document_key']='|'.join([r['company_id'],r['document_type'],r['reference_date'],str(r['filing_version']),r['document_id']]);index[r['canonical_id']]=r
    values,evidence=h.audit.load_original_csv(index);results=[]
    for r in nodes:
        node=r.pop('node')
        try:
            answer=h.calc(node,values);delta=abs(answer-Decimal(r['value']))
            r.update(independent_value=str(answer),difference=str(delta),status='passed' if delta<=Decimal('.000001') else 'mismatch')
        except (ValueError,KeyError,TypeError,ArithmeticError) as exc:r.update(status='source_or_parser_not_resolved',detail=str(exc))
        results.append(r)
    pl.DataFrame(results,infer_schema_length=None).write_parquet(O/'route_conflict_independent.parquet')
    pl.DataFrame(evidence,infer_schema_length=None).write_parquet(O/'route_conflict_source_rows.parquet')
    summary={'routes':len(results),'source_rows':len(evidence),'results':dict(pl.DataFrame(results).group_by('status').len().iter_rows()),'meaning':'Reproduces contradiction; does not arbitrarily approve either route'}
    (O/'route_conflict_independent.json').write_text(json.dumps(summary,indent=2),'utf8');print(summary,flush=True)
if __name__=='__main__':main()
