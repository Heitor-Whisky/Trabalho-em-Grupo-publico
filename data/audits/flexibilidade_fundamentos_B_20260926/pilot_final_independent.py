"""Reproduce stratified changed cells with stdlib CSV/ZIP and Decimal."""
from pathlib import Path
import importlib.util,json,random
from decimal import Decimal
import polars as pl
O=Path(__file__).parent;P=O.parent/'consistencia_mestrado_20260926';B=O.parent/'continuidade_fundamentos_B_20260918';KEY=['company_id','reference_date','variable']
spec=importlib.util.spec_from_file_location('independent_helpers',P/'independent.py');h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
def main():
    c=pl.read_parquet(O/'pilot_comparacao_celulas.parquet');rng=random.Random(20260926);targets=set()
    for var in ['revenue_ttm','ebit_ttm','net_income_total_ttm','cfo_ttm','dda_income_ttm','ebitda_ttm','ebitda_margin','capex_quarter','capex_ttm','fcf_ttm','net_debt_ebitda','roic_research','dda_estimated_ttm','ebitda_estimated_ttm','ebitda_margin_estimated','net_debt_ebitda_estimated_identified']:
        for change in ['Recuperada','Alterada','Restringida','Nova variante estimada']:
            pool=c.filter((pl.col('variable')==var)&(pl.col('change')==change)&(pl.col('value').is_not_null() if change=='Nova variante estimada' else pl.lit(True))).select(KEY).rows()
            targets.update(rng.sample(pool,min(2,len(pool))))
    targets.update(('BR_CVM_014826',d,v) for d,v in [('2022-12-31','revenue_quarter'),('2023-09-30','revenue_ttm_yoy')])
    targets.update(('BR_CVM_009512','2014-09-30',v) for v in ['revenue_ttm','ebit_ttm','net_income_total_ttm'])
    targets.update(('BR_CVM_005258','2018-06-30',v) for v in ['ebit_ttm','dda_income_ttm','ebitda_ttm','roic_research'])
    targets=pl.DataFrame(sorted(targets),schema=KEY,orient='row');records=[]
    for receipt in [{'path':str(p),'company_id':p.stem} for p in sorted((O/'pilot_v4/integration_partitions').glob('*.parquet'))]:
        wanted=targets.filter(pl.col('company_id')==receipt['company_id'])
        if wanted.height:records.extend(pl.scan_parquet(receipt['path']).join(wanted.lazy(),on=KEY,how='semi').collect().to_dicts())
    ids=set();nodes={};errors={}
    for r in records:
        key=tuple(r[k] for k in KEY)
        try:nodes[key]=json.loads(r['calculation_json']);ids|=h.ids(nodes[key])
        except (ValueError,KeyError,TypeError) as exc:errors[key]=str(exc)
    canonical=pl.scan_parquet('data/research/round5/canonical/*.parquet').filter(pl.col('canonical_id').is_in(sorted(ids))).collect()
    index={}
    for r in canonical.to_dicts():
        r['document_key']='|'.join([r['company_id'],r['document_type'],r['reference_date'],str(r['filing_version']),r['document_id']]);index[r['canonical_id']]=r
    values,evidence=h.audit.load_original_csv(index)
    docrows=pl.read_parquet(B/'documentary_accounts_complete.parquet').filter(pl.col('canonical_id').is_in(sorted(ids))).to_dicts()
    dv,de=h.audit.pdf_evidence(docrows);values.update(dv);results=[]
    for r in records:
        key=tuple(r[k] for k in KEY);out={k:r[k] for k in KEY}|{'value':r['value'],'knowledge_date':r['knowledge_date'],'reasons':r['reasons'],'formula':r['formula']}
        try:
            if key in errors:raise ValueError(errors[key])
            origins=h.ids(nodes[key]);answer=h.calc(nodes[key],values)
            dates=[index[i]['filing_date'] if i in index else next(x['available_date'] for x in docrows if x['canonical_id']==i) for i in origins]
            delta=None if r['value'] is None else abs(answer-Decimal(str(r.get('value_decimal') or r['value'])))
            out.update(independent_value=str(answer),difference=str(delta) if delta is not None else None,at_cutoff=all(x<=r['knowledge_date'] for x in dates),sources=sorted(origins))
            out['result']='restricted_not_released_by_arithmetic' if r['value'] is None else 'passed' if delta<=Decimal('.000001') and out['at_cutoff'] else 'needs_documentary_review'
        except (ValueError,KeyError,TypeError,StopIteration,ArithmeticError) as exc:out.update(result='not_reproduced_by_auditor',detail=str(exc))
        results.append(out)
    for name,rows in [('independent_calculations',results),('independent_csv_rows',evidence),('independent_pdf_rows',de)]:
        pl.DataFrame(rows,infer_schema_length=None).write_parquet(O/('pilot_final_'+name+'.parquet'))
    summary={'seed':20260926,'sample':len(records),'companies':len({r['company_id'] for r in records}),'csv_rows':len(evidence),'pdf_rows':len(de),
      'results':dict(pl.DataFrame(results).group_by('result').len().iter_rows()),'limit':'Independent arithmetic/source validation does not prove accounting comparability.'}
    (O/'pilot_final_independent_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(summary)
if __name__=='__main__':main()
