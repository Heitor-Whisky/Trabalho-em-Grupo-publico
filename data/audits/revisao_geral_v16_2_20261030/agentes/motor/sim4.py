import sys; sys.path.insert(0,'C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor')
from harness import *
for c,lo,hi in [('BR_CVM_026069','2021-01-01','2022-06-30')]:
    rows,docs=load(c)
    print(c,[ (d['document_key'].split('|',1)[1],d['filing_date'],d['regimes']) for d in sorted(docs,key=lambda d:d['reference_date']) if lo<=d['reference_date']<=hi])
    for r in sorted([r for r in rows if r['statement_type'] in('DRE','DFC_MI') and r['account_code'] in('3.01','6.01') and lo<=r['end_date']<=hi and r.get('start_date')],key=lambda r:(r['account_code'],r['end_date'],r['start_date'],r['document_key'],r['consolidated'])):
        print(r['account_code'],r['document_key'].split('|',1)[1],r['consolidated'],r['exercise_order'],r['start_date'],r['end_date'],float(r['analytic_value']) if r['analytic_value'] is not None else None,r['quality_status'])
    sp=ScopePolicy(POL)
    for ref in ['2021-12-31','2022-03-31','2022-06-30']:
        o=observation(docs,ref); e=engine(rows,docs,o,sp); calc=ResearchIndicators(e,dictionary)
        for n in ['revenue','cfo']:
            t=calc.component(n,ref,True); inner=(t.calculation.get('inputs') or [{}])[0]
            print(ref,n,e.consolidated,t.value,sorted(t.reasons)[:3],inner.get('selected_route'),inner.get('comparison'),[ (inner.get(k,{}).get('value'),inner.get(k,{}).get('reasons',[])[:2]) for k in('quarter_sum_route','accumulated_route')])
