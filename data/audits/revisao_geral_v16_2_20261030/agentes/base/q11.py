import json,sys,os
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',60)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import ols,two_way,demean,winsor_by_date
from marketdata.estimation.models import in_sample
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'));sets=cfg['grid']['sets'];Y='return_future_pct_winsor'
m=b[~b.formacao_2011].copy()
for s in ['basico','ampliado']:
    xs=sets[s];d=m[m['complete_'+s]].dropna(subset=[Y]+xs).sort_values(['company_id','formation_date']).copy()
    p=d.copy()
    for x in xs:p[x+'_po']=d[x]-d.groupby('company_id')[x].transform(lambda z:z.shift().expanding(min_periods=8).mean())
    xp=[x+'_po' for x in xs];q=p.dropna(subset=xp)
    Z=q[[Y]+xp]-q.groupby('formation_date')[[Y]+xp].transform('mean');X=Z[xp].to_numpy();bb,e=ols(Z[Y].to_numpy(),X)
    se=two_way(X,e,q.company_id.to_numpy(),q.formation_date.to_numpy(),slice(0,len(xs)))[1]
    W=demean(q,[Y]+xs,['company_id','formation_date']);X2=W[xs].to_numpy();b2,e2=ols(W[Y].to_numpy(),X2)
    se2=two_way(X2,e2,q.company_id.to_numpy(),q.formation_date.to_numpy(),slice(0,len(xs)))[1]
    print(s,'n',len(q));print(' past-only',{v:(round(float(bb[i]),3),round(float(bb[i]/se[i]),2)) for i,v in enumerate(xs)});print(' FE       ',{v:(round(float(b2[i]),3),round(float(b2[i]/se2[i]),2)) for i,v in enumerate(xs)})
# DFC presentation restatements at Dec year-ends
P=R+r"\data\exports\v16_2_20261030\painel_fundamentos.parquet"
p=pd.read_parquet(P,columns=['company_id','reference_date','cfo_ytd_same_doc','cfo_ytd_same_doc_prior_year','net_income_total_ytd_same_doc','net_income_total_ytd_same_doc_prior_year','assets_average']);p['ref']=pd.to_datetime(p.reference_date)
q=p[p.ref.dt.month==12].sort_values(['company_id','ref']).copy()
for v in ['cfo','net_income_total']:
    q['first']=q.groupby('company_id')[v+'_ytd_same_doc'].shift()
    prev_ok=q.groupby('company_id').ref.shift().eq(q.ref-pd.DateOffset(years=1))
    q['r']=100*(q[v+'_ytd_same_doc_prior_year']-q['first'])/q.assets_average
    x=q[prev_ok&q.r.notna()]
    print(v,'year-ends',len(x),'restated>1pp',int((x.r.abs()>1).sum()),'>5pp',int((x.r.abs()>5).sum()),'>10pp',int((x.r.abs()>10).sum()),'cos>5',x[x.r.abs()>5].company_id.nunique())
b2=b[b.reference_date.astype(str).str[:10].isin(['2025-03-31','2025-06-30','2025-09-30'])&b.name.str.contains('MAGAZINE|Casas Bahia')][['name','formation_date','reference_date','cfo_assets_pct','cfo_assets_pct_winsor','complete_mercado']]
print(b2.to_string())
# effect of dropping those six on the 2025 upper bounds is direct: list top values by date
for dt in ['2025-06-30','2025-09-30','2025-12-31']:
    x=b[b.formation_date==dt].cfo_assets_pct.dropna().sort_values(ascending=False).head(6).round(1).tolist();print(dt,x)
