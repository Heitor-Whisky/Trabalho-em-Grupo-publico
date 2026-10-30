import sys; sys.path.insert(0,'C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor')
from harness import *
c='BR_CVM_022691'
rows,docs=load(c)
ST="DFC_MI:1,DRA:1,DRE:1,DVA:1"
def entry(doc,order,start,end,ev):
    return {"document_key":doc,"company_id":c,"restricted_windows":[{"exercise_order":order,"start_date":start,"end_date":end,"statements":ST}],"equivalence":"equivalente","basis":"simulacao","evidence_available_date":ev}
E1=entry("BR_CVM_022691|ITR|2017-03-31|1|64636","ÚLTIMO","2017-01-01","2017-03-31","2017-05-03")
E2=entry("BR_CVM_022691|DFP|2016-12-31|2|65995","ÚLTIMO","2016-01-01","2016-12-31","2017-05-25")
E3=entry("BR_CVM_022691|ITR|2016-09-30|1|60190","ÚLTIMO","2016-01-01","2016-09-30","2016-10-26")
E4=entry("BR_CVM_022691|ITR|2018-03-31|1|73882","PENÚLTIMO","2017-01-01","2017-03-31","2018-05-07")
def scen(name,extra):
    p=copy.deepcopy(POL); p['operand_level_individual_equivalent']+=extra
    sp=ScopePolicy(p)
    for ref in ['2017-06-30','2017-09-30','2018-03-31']:
        obs=observation(docs,ref); e=engine(rows,docs,obs,sp); calc=ResearchIndicators(e,dictionary)
        q=calc.component('cfo',ref); t=calc.component('cfo',ref,True)
        inner=(t.calculation.get('inputs') or [{}])[0]
        print(f"{name:10s} {ref} Q={q.value} {sorted(q.reasons)[:2]} TTM={t.value} {sorted(t.reasons)[:3]} rota={inner.get('selected_route')} cmp={inner.get('comparison')} basis={[ (inner.get(k,{}).get('calculation',{}).get('accounting_basis') or {}).get('status') for k in ('quarter_sum_route','accumulated_route')]}")
scen('so_E1',[E1])
scen('E1+E2',[E1,E2])
scen('E2+E3',[E2,E3])
scen('E1+E2+E3',[E1,E2,E3])
scen('E1+E4',[E1,E4])
scen('todas',[E1,E2,E3,E4])
