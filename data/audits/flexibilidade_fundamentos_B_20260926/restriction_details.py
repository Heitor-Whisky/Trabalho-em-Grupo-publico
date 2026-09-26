"""Material route contradictions exposed by newly feasible alternatives."""
from pathlib import Path
import json,polars as pl
O=Path(__file__).parent;P=O.parent/'recuperacao_cobertura_B_20260926'
K=['company_id','reference_date','variable']
def main():
    variables=['revenue_ttm','ebit_ttm','net_income_total_ttm','net_income_owners_ttm','cfo_ttm']
    old=pl.scan_parquet(P/'validated_final/analytical_long.parquet').filter(pl.col('variable').is_in(variables)&pl.col('value').is_not_null()).select(K+[pl.col('value').alias('previous_value')])
    new=pl.scan_parquet(O/'regenerated_v4/basic/full_fundamentals.parquet').filter(pl.col('variable').is_in(variables)&pl.col('value').is_null())
    changed=new.join(old,on=K,validate='1:1').collect();changed.write_parquet(O/'basic_new_restrictions.parquet')
    rows=[];evidence=[]
    for r in changed.iter_rows(named=True):
        t=json.loads(r['calculation_json']);a=t.get('quarter_sum_route',{});b=t.get('accumulated_route',{});c=t.get('route_precision_check') or {}
        explanation='Rotas agora calculáveis divergem acima do limite; nenhuma escolhida arbitrariamente.' if c else 'Revisão de comparativo pertinente: os operandos não possuem base reconciliada no corte; documentos e valores constam da linhagem.'
        rows.append({k:r[k] for k in K+['previous_value']}|{'quarter_sum':float(a['value']) if a.get('value') is not None else None,'annual_ytd':float(b['value']) if b.get('value') is not None else None,
            'difference':float(c['difference']) if c.get('difference') is not None else None,'tolerance':float(c['bound']) if c.get('bound') is not None else None,
            'reason':'; '.join(r['reasons']),'explanation':explanation})
        evidence.append({k:r[k] for k in K}|{'quarter_sum':a,'annual_ytd':b,'comparison':c})
    pl.DataFrame(rows,infer_schema_length=None).write_parquet(O/'basic_new_restrictions_summary.parquet')
    (O/'basic_new_restriction_route_summary.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),'utf8')
    print('New basic restrictions with detailed routes:',len(rows),flush=True)
if __name__=='__main__':main()
