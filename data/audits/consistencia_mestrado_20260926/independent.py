"""Independent CSV/Decimal arithmetic for a deterministic, stratified sample."""
from pathlib import Path
import os
import importlib.util,json,random
from decimal import Decimal
import polars as pl
O=Path(__file__).resolve().parent;ROOT=O.parents[2];B=O.parent/'continuidade_fundamentos_B_20260918';KEY=['company_id','reference_date','variable'];RUN=Path(os.environ.get('MARKETDATA_DELIVERY_RUN',str(O/'validated_final_v3')))
spec=importlib.util.spec_from_file_location('prior_independent',B/'validate_independent.py');audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
def ids(node):
    node=audit.chosen(node)
    if 'selected_components' in node:
        return set().union(*(ids(json.loads(x['calculation_json'])) for x in node['selected_components']))
    if 'inputs' in node:return set().union(*(ids(x) for x,w in zip(node['inputs'],node.get('weights',[1]*len(node['inputs']))) if Decimal(str(w))!=0))
    if 'numerator' in node:return ids(node['numerator'])|ids(node['denominator'])
    return audit.source_ids(node)
def calc(node,values):
    node=audit.chosen(node)
    if 'selected_components' in node:
        operands=[calc(json.loads(x['calculation_json']),values) for x in node['selected_components']]
        if node.get('operation')=='mean':return sum(operands,Decimal(0))/len(operands)
        return operands[0]/operands[1] if len(operands)==2 else operands[0]
    if 'inputs' in node:
        if node.get('method')=='mean' and 'weights' not in node:return sum((calc(x,values) for x in node['inputs']),Decimal(0))/len(node['inputs'])
        return sum((Decimal(str(w))*calc(x,values) for x,w in zip(node['inputs'],node['weights']) if Decimal(str(w))!=0),Decimal(0))
    if 'numerator' in node:return calc(node['numerator'],values)/calc(node['denominator'],values)
    return audit.evaluate(node,values)
def main():
    new=pl.scan_parquet(RUN/'analytical_long.parquet')
    old=pl.scan_parquet(B/'B_final_continuity/analytical_long.parquet').select(KEY+[pl.col('value').alias('old')])
    small=new.select(KEY+['value']).join(old,on=KEY,validate='1:1').collect()
    rng=random.Random(20260926);targets=set()
    for variable in ['ebitda_ttm','capex_ttm','fcf_ttm','roic_research','roa_ttm','roe_total_ttm','asset_turnover_ttm','cfo_assets_ttm','net_debt_ebitda','revenue_quarter','net_income_total_ttm']:
        pool=small.filter((pl.col('variable')==variable)&pl.col('value').is_not_null() & ~pl.col('value').eq_missing(pl.col('old'))).select(KEY).rows()
        targets.update(rng.sample(pool,min(2,len(pool))))
    targets.update((r['company_id'],r['reference_date'],v) for r in pl.read_parquet(O/'baseline_ebitda_mismatches.parquet').to_dicts() for v in ['ebit_ttm','dda_income_ttm','ebitda_ttm'])
    targets.update((c,d,v) for c,d in [('BR_CVM_005410','2023-03-31'),('BR_CVM_005258','2016-06-30')] for v in ['cfo_ttm','assets_average','cfo_assets_ttm','capex_ttm','fcf_ttm'])
    targets.update(('BR_CVM_014826',d,v) for d,v in [('2022-12-31','revenue_quarter'),('2023-09-30','revenue_growth_ttm')])
    selected=new.join(pl.DataFrame(sorted(targets),schema=KEY,orient='row').lazy(),on=KEY,how='semi').collect().to_dicts()
    allids=set();nodes={};errors={}
    for r in selected:
        key=tuple(r[k] for k in KEY)
        try:allids|=ids(json.loads(r['calculation_json']));nodes[key]=json.loads(r['calculation_json'])
        except (ValueError,KeyError,TypeError) as exc:errors[key]=str(exc)
    for r in pl.read_csv(O/'example_basis_evidence.csv').to_dicts():
        if r['path'].endswith('revisions'):
            for revision in json.loads(r['detail_json']):allids.update(revision.get('evidence',[]))
    canonical=pl.scan_parquet(ROOT/'data/research/round5/canonical/*.parquet').filter(pl.col('canonical_id').is_in(sorted(allids))).collect()
    index={}
    for r in canonical.to_dicts():
        r['document_key']='|'.join([r['company_id'],r['document_type'],r['reference_date'],str(r['filing_version']),r['document_id']]);index[r['canonical_id']]=r
    values,evidence=audit.load_original_csv(index)
    docrows=pl.read_parquet(B/'documentary_accounts_complete.parquet').filter(pl.col('canonical_id').is_in(sorted(allids))).to_dicts()
    dv,de=audit.pdf_evidence(docrows);values.update(dv)
    results=[]
    for r in selected:
        key=tuple(r[k] for k in KEY);row={k:r[k] for k in KEY};row.update(value=r['value'],formula=r['formula'],knowledge_date=r['knowledge_date'],observation_document=r['observation_document'],reasons=r['reasons'])
        try:
            if key in errors:raise ValueError(errors[key])
            origin=ids(nodes[key]);ind=calc(nodes[key],values)
            dates=[index[i]['filing_date'] if i in index else next(x['available_date'] for x in docrows if x['canonical_id']==i) for i in origin]
            row.update(independent_value=str(ind),sources=sorted(origin),at_cutoff=all(d<=r['knowledge_date'] for d in dates))
            if r['value'] is None:row['result']='restricted_not_released_by_arithmetic'
            else:
                delta=abs(ind-Decimal(str(r.get('value_decimal') or r['value'])));row['difference']=str(delta)
                row['result']='passed' if delta<=Decimal('0.000001') and row['at_cutoff'] else 'needs_documented_treatment_review'
        except (ValueError,KeyError,TypeError,StopIteration,ArithmeticError) as exc:
            row.update(result='not_reproduced_by_this_auditor',detail=str(exc))
        results.append(row)
    from marketdata.services.analytical_export import export_bytes
    for name,rows in [('independent_calculations',results),('independent_csv_rows',evidence),('independent_pdf_rows',de)]:
        f=pl.DataFrame(rows,infer_schema_length=None);f.write_parquet(O/(name+'.parquet'));(O/(name+'.csv')).write_bytes(export_bytes(f,'csv'))
    summary={'seed':20260926,'sample':len(results),'companies':len(set(r['company_id'] for r in results)),'raw_csv_rows':len(evidence),'pdf_rows':len(de),'results':dict(pl.DataFrame(results).group_by('result').len().iter_rows()),'limit':'Arithmetic and source checks are not proof of accounting comparability; unsupported audit routes remain explicit.'}
    (O/'independent_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(summary)
if __name__=='__main__':main()
