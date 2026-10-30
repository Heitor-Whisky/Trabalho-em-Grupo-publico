import sys; sys.path.insert(0,'C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor')
from harness import *
c='BR_CVM_022691'
rows,docs=load(c)
ST="DFC_MI:1,DRA:1,DRE:1,DVA:1"
def entry(doc,order,start,end,ev):
    return {"document_key":doc,"company_id":c,"restricted_windows":[{"exercise_order":order,"start_date":start,"end_date":end,"statements":ST}],"equivalence":"equivalente","basis":"simulacao","evidence_available_date":ev}
E1=entry("BR_CVM_022691|ITR|2017-03-31|1|64636","ÚLTIMO","2017-01-01","2017-03-31","2017-05-03")
E2=entry("BR_CVM_022691|DFP|2016-12-31|2|65995","ÚLTIMO","2016-01-01","2016-12-31","2017-05-25")
def scen(name,extra,comps,refs):
    p=copy.deepcopy(POL); p['operand_level_individual_equivalent']+=extra
    sp=ScopePolicy(p)
    for ref in refs:
        obs=observation(docs,ref); e=engine(rows,docs,obs,sp); calc=ResearchIndicators(e,dictionary)
        for n in comps:
            q=calc.component(n,ref); t=calc.component(n,ref,True)
            inner=(t.calculation.get('inputs') or [{}])[0]
            print(f"{name:7s} {ref} cons={e.consolidated} {n:8s} Q={q.value} TTM={t.value} {sorted(t.reasons)[:2]} rota={inner.get('selected_route')} cmp={inner.get('comparison')}")
scen('base',[],['cfo','revenue','ebit'],['2017-06-30','2017-09-30'])
scen('E2',[E2],['cfo'],['2017-06-30','2017-09-30','2018-03-31'])
scen('E1',[E1],['cfo'],['2017-03-31'])
scen('E1+E2',[E1,E2],['cfo','revenue','ebit'],['2017-06-30','2017-09-30'])
