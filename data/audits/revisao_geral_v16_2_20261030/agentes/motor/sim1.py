import sys; sys.path.insert(0,'C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor')
from harness import *
c='BR_CVM_022691'
rows,docs=load(c)
print('rows',len(rows),'exclude keys',{k:(v if k!='exclude' else len(v)) for k,v in cfg['method_invariant_cash_flow_totals'].items()} if isinstance(cfg['method_invariant_cash_flow_totals'],dict) else cfg['method_invariant_cash_flow_totals'])
# linhas brutas de 6.01
for r in sorted([r for r in rows if r['statement_type']=='DFC_MI' and r['account_code']=='6.01' and '2016-01-01'<=r['end_date']<='2018-03-31'],key=lambda r:(r['end_date'],r['start_date'],r['document_key'],r['consolidated'])):
    print(r['document_key'].split('|',1)[1],r['consolidated'],r['exercise_order'],r['start_date'],r['end_date'],r['analytic_value'],r['quality_status'],r.get('applied_rule_ids'),'|',r['account_name'][:40])
sp=ScopePolicy(POL)
def run(sp,label):
    for ref in ['2017-03-31','2017-06-30','2017-09-30','2017-12-31','2018-03-31','2018-06-30']:
        obs=observation(docs,ref); e=engine(rows,docs,obs,sp); calc=ResearchIndicators(e,dictionary)
        q=calc.component('cfo',ref); t=calc.component('cfo',ref,True)
        print(label,ref,'cons',e.consolidated,'Q',q.value,sorted(q.reasons)[:3],'TTM',t.value,sorted(t.reasons)[:4],t.calculation.get('inputs',[{}])[0].get('selected_route') if t.calculation.get('inputs') else None, [x['status'] for x in e.scope_operand_log])
run(sp,'base')
