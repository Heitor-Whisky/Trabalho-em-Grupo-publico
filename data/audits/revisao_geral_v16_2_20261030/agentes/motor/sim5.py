import sys; sys.path.insert(0,'C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor')
from harness import *
from marketdata.analytics.knowledge_quarters import quarter_end
def ent(c,doc,order,start,end,ev,st):
    return {"document_key":doc,"company_id":c,"restricted_windows":[{"exercise_order":order,"start_date":start,"end_date":end,"statements":st}],"equivalence":"equivalente","basis":"simulacao","evidence_available_date":ev}
def sp(extra):
    p=copy.deepcopy(POL); p['operand_level_individual_equivalent']+=extra; return ScopePolicy(p)
# Armac
c='BR_CVM_026069'; rows,docs=load(c)
print([ (d['document_key'][7:],d['filing_date'],d['regimes']) for d in sorted(docs,key=lambda d:d['reference_date']) if '2021-01-01'<=d['reference_date']<='2021-12-31'])
d='BR_CVM_026069|ITR|2022-03-31|1|114649'
E=[ent(c,d,'PENÚLTIMO','2021-01-01','2021-03-31','2022-05-01','DFC_MI:1,DRA:1,DRE:1,DVA:1')]
obsdate=[x['filing_date'] for x in docs if x['document_key']==d][0]; E[0]['evidence_available_date']=obsdate
for name,s in [('base',sp([])),('entrada',sp(E))]:
    for ref in ['2022-03-31','2022-06-30']:
        o=observation(docs,ref); e=engine(rows,docs,o,s); calc=ResearchIndicators(e,dictionary)
        for n in ['revenue','cfo','ebit']:
            t=calc.component(n,ref,True); pr=calc.component(n,quarter_end(ref,-4) if False else ('2021-03-31' if ref=='2022-03-31' else '2021-06-30'),True)
            print(name,ref,n,'TTM',t.value,sorted(t.reasons)[:2],'TTM_ant',pr.value,sorted(pr.reasons)[:2],'yoy',(float(t.value)/float(pr.value)-1) if t.value and pr.value and pr.value>0 else None)
# Rio Paranapanema
c='BR_CVM_018368'; rows,docs=load(c)
d='BR_CVM_018368|DFP|2023-12-31|1|134350'
fd=[x['filing_date'] for x in docs if x['document_key']==d][0]
print('regimes',[x['regimes'] for x in docs if x['document_key']==d])
E=[ent(c,d,'ÚLTIMO',None,'2023-12-31',fd,'BPA:1,BPP:1')]
for name,s in [('base',sp([])),('entrada',sp(E))]:
    ref='2023-12-31'
    o=observation(docs,ref); e=engine(rows,docs,o,s); calc=ResearchIndicators(e,dictionary)
    print(name,'cons',e.consolidated,'equity',calc.component('equity',ref).value,'cash',calc.component('cash',ref).value,'debt',calc.component('debt_long',ref).value,'rev Q',calc.component('revenue',ref).value,[x['status'] for x in e.scope_operand_log if x['window']['end_date']==ref])
