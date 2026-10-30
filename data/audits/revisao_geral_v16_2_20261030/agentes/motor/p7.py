import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
f=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/aceitas_flags.parquet')
sel=f.filter('conflict').select('company_id','reference_date','variable').sample(n=400,seed=1)
rows=pl.scan_parquet(p).join(sel.lazy(),on=['company_id','reference_date','variable']).select('company_id','reference_date','variable','value','calculation_json').collect(engine='streaming')
from collections import Counter
cnt=Counter();diff=[]
def top(calc):
    o=calc.get('original_route',calc)
    n=o
    while isinstance(n,dict) and 'selected_route' not in n:
        i=n.get('inputs')
        if isinstance(i,list) and i: n=i[0]
        else: break
    return o,n
shown=0
for r in rows.iter_rows(named=True):
    c=json.loads(r['calculation_json']); o,n=top(c)
    if 'selected_route' not in n: cnt['sem_selection']+=1; continue
    d=n.get('reported_route',{}); q=n.get('quarter_sum_route',{}); a=n.get('accumulated_route',{})
    key=(n.get('comparison'),bool(d.get('value')),bool(q.get('value')),bool(a.get('value')),tuple(sorted(set(d.get('reasons',[])))[:3]),'pref' if n.get('route_preference_assumption') else '')
    cnt[key]+=1
    v=[x for x in (d.get('value'),q.get('value'),a.get('value')) if x]
    if v:
        rel=abs(float(v[0])-r['value'])/max(abs(r['value']),1)
        diff.append(rel)
    if shown<4:
        shown+=1
        print(r['company_id'],r['reference_date'],r['variable'],r['value'],'| rep',d.get('value'),d.get('reasons'),'| q',q.get('value'),q.get('reasons')[:3] if q.get('reasons') else [],'| acc',a.get('value'),a.get('reasons')[:3] if a.get('reasons') else [], '| sel',n.get('selected_route'),n.get('comparison'),[x for x in n if 'check' in x or 'assum' in x or 'unres' in x])
for k,v in cnt.most_common(12): print(v,k)
import statistics
if diff:
    diff.sort(); print('n',len(diff),'mediana',statistics.median(diff),'p90',diff[int(.9*len(diff))],'max',diff[-1])
