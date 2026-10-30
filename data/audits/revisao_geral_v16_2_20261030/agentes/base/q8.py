import json,sys,os
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',70)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import ols,two_way,cluster_se,demean,student_p,nw_t,by_date_demeaned,winsor_by_date
from marketdata.estimation.models import in_sample,fama_macbeth_slopes
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
E=R+r"\data\audits\estimacao_v16_2_20261030\v16_2"
b=pd.read_parquet(B+r"\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date);b['return_known_date']=pd.to_datetime(b.return_known_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'));sets=cfg['grid']['sets']
Y='return_future_pct_winsor'
dic=pd.read_parquet(B+r"\dicionario.parquet")
for v in ['ttm_trimestres_aceitos','continuidade_sem_ponte','cfo_ttm','cfo_assets_ttm']:
    print(v,dic[dic.variable==v][['definition','limitation']].to_dict('records'))
print([c for c in b.columns if 'route' in c and ('cfo' in c or 'roa' in c)])
m=b[~b.formacao_2011].copy()
def rows(d,y,xs,only=None):
    r=pd.DataFrame(in_sample(d,y,xs))
    r['tp']=np.where(r.modelo=='fama_macbeth',r.t,r.t_duplo);r['pp']=np.where(r.modelo=='fama_macbeth',r.p_t,r.p_duplo_t)
    r=r[['modelo','variavel','coef','tp','pp','n']]
    return r if only is None else r[r.variavel.isin(only)]
# Bridge
P=R+r"\data\exports\v16_2_20261030\painel_fundamentos.parquet"
pc=['company_id','reference_date','net_income_total_ttm','net_income_total_ytd_same_doc','net_income_total_ytd_same_doc_prior_year','cfo_ttm','cfo_ytd_same_doc','cfo_ytd_same_doc_prior_year','cfo_ttm__route_class','net_income_total_ttm__route_class']
p=pd.read_parquet(P,columns=pc);p['ref']=pd.to_datetime(p.reference_date)
dec=m[pd.to_datetime(m.reference_date).dt.month.isin([3,6,9])&(m.revenue_growth_expected_months==pd.to_datetime(m.reference_date).dt.month)].company_id.unique()
out={}
for v in ['net_income_total','cfo']:
    fy=p[p.ref.dt.month==12].assign(y=lambda x:x.ref.dt.year)[['company_id','y',v+'_ytd_same_doc']].rename(columns={v+'_ytd_same_doc':'fy'})
    q=p[p.ref.dt.month.isin([3,6,9])].assign(y=lambda x:x.ref.dt.year-1).merge(fy,on=['company_id','y'],how='left')
    q['implied_'+v]=q[v+'_ytd_same_doc']+q.fy-q[v+'_ytd_same_doc_prior_year']
    out[v]=q[['company_id','ref','implied_'+v,v+'_ttm__route_class']]
m['ref']=pd.to_datetime(m.reference_date)
for v,q in out.items():m=m.merge(q,on=['company_id','ref'],how='left')
m['nonDec']=~m.company_id.isin(dec)
for v,col in [('cfo','cfo_ttm'),('net_income_total','net_income_total_ttm')]:
    m['gap_'+v]=100*(m[col]-m['implied_'+v])/m.assets_average
    s=m[~m.nonDec&m['gap_'+v].notna()]
    print(v,'rows',len(s),'gt1pp',int((s['gap_'+v].abs()>1).sum()),'gt5pp',int((s['gap_'+v].abs()>5).sum()),'gt10pp',int((s['gap_'+v].abs()>10).sum()),'firms gt5',s[s['gap_'+v].abs()>5].company_id.nunique())
    print(s.assign(g5=s['gap_'+v].abs()>5).groupby(v+'_ttm__route_class').g5.agg(['size','sum']))
    print('  no ampliado gt5',int(((s['gap_'+v].abs()>5)&s.complete_ampliado).sum()),'no mercado gt5',int(((s['gap_'+v].abs()>5)&s.complete_mercado).sum()), 'q99 abs',s['gap_'+v].abs().quantile(.99))
# date concentration of cfo artefact
s=m[~m.nonDec&(m.gap_cfo.abs()>5)&m.complete_ampliado]
print(s.groupby(s.formation_date.dt.year).size().to_dict())
print(s.reindex(s.gap_cfo.abs().sort_values(ascending=False).index).head(15)[['name','formation_date','reference_date','cfo_ttm','implied_cfo','gap_cfo','cfo_assets_pct_winsor','cfo_ttm__route_class']].to_string())
# sensitivity: base numbers
xa=sets['ampliado'];xm=sets['mercado']
d0=m[m.complete_ampliado].dropna(subset=[Y]+xa)
print('BASE');print(rows(d0,Y,xa,['cfo_assets_pct_winsor','roa_pct_winsor']).to_string())
# (a) drop rows gap>5pp
d1=d0[~((~d0.nonDec)&(d0.gap_cfo.abs()>5))]
print('DROP cfo gap>5pp, n',len(d1));print(rows(d1,Y,xa,['cfo_assets_pct_winsor','roa_pct_winsor']).to_string())
# (b) replace by same-document bridge where available and gap>1pp, re-winsor by date on the rows
d2=d0.copy()
hit=(~d2.nonDec)&(d2.gap_cfo.abs()>1)
d2['cfo_alt']=np.where(hit,100*d2.implied_cfo/d2.assets_average,d2.cfo_assets_pct)
d2['cfo_alt_w']=winsor_by_date(d2,'cfo_alt')
xa2=[('cfo_alt_w' if x=='cfo_assets_pct_winsor' else x) for x in xa]
print('REPLACE',int(hit.sum()));print(rows(d2,Y,xa2,['cfo_alt_w','roa_pct_winsor']).to_string())
# roa
d3=d0.copy();hit=(~d3.nonDec)&(d3.gap_net_income_total.abs()>1)
d3['roa_alt']=np.where(hit,100*d3.implied_net_income_total/d3.assets_average,d3.roa_pct);d3['roa_alt_w']=winsor_by_date(d3,'roa_alt')
print('ROA REPLACE',int(hit.sum()));print(rows(d3,Y,[('roa_alt_w' if x=='roa_pct_winsor' else x) for x in xa],['roa_alt_w']).to_string())
# upper bounds with and without
l=pd.read_parquet(B+r"\limites_winsorizacao.parquet").query("variable=='cfo_assets_pct'")
# Same-sets winsor within set
d=m[m.complete_mercado].dropna(subset=[Y]+xm).copy()
base=rows(d,Y,xm)
rw=d.copy()
map_={'return_future_pct_winsor':'return_future_pct','roa_pct_winsor':'roa_pct','equity_assets_pct_winsor':'equity_assets_pct','cfo_assets_pct_winsor':'cfo_assets_pct','revenue_growth_pct_winsor':'revenue_growth_pct','debt_assets_pct_winsor':'debt_assets_pct','bm_winsor':'bm','mom_pct_winsor':'mom_pct','beta_capm_winsor':'beta_capm'}
for w,o in map_.items():rw[w]=winsor_by_date(rw,o)
alt=rows(rw,Y,xm)
c=base.merge(alt,on=['modelo','variavel'],suffixes=('','_rw'))
c['dt']=c.tp_rw-c.tp;print('REWIN mercado inside set');print(c.reindex(c.dt.abs().sort_values(ascending=False).index).head(8)[['modelo','variavel','coef','coef_rw','tp','tp_rw']].to_string())
print('sig flips',int(((c.pp<.05)!=(c.pp_rw<.05)).sum()))
print(c[(c.pp<.05)!=(c.pp_rw<.05)][['modelo','variavel','coef','coef_rw','tp','tp_rw']].to_string())
# changed values
print({w:int((rw[w]-d[w]).abs().gt(1e-9).sum()) for w in map_})
# raw y
print('RAW y');
for s,xs in [('basico',sets['basico']),('ampliado',xa),('mercado',xm)]:
    dd=m[m['complete_'+s]].dropna(subset=[Y]+xs)
    a=rows(dd,Y,xs);bb=rows(dd,'return_future_pct',xs)
    c=a.merge(bb,on=['modelo','variavel'],suffixes=('','_raw'));print(s,'flips',int(((c.pp<.05)!=(c.pp_raw<.05)).sum()))
    print(c[(c.pp<.05)|(c.pp_raw<.05)][['modelo','variavel','coef','coef_raw','tp','tp_raw','pp','pp_raw']].to_string())
# FM lags
print('FM lags')
for s,xs in [('basico',sets['basico']),('ampliado',xa),('mercado',xm)]:
    dd=m[m['complete_'+s]].dropna(subset=[Y]+xs);S=fama_macbeth_slopes(dd,Y,xs)
    r={v:[round(nw_t(S[:,i],l)[0],2) for l in (0,1,3,6)] for i,v in enumerate(xs)};print(s,len(S),r)
# variants inadmissible use
print('bm_neg finite',int((b.equity_total/b.market_value.where(b.market_value>0)).notna().sum()),'bm_admissible',int(b.bm_admissible.sum()))
bmneg=b.equity_total/b.market_value.where(b.market_value>0)
print('bm_neg finite but equity<=0',int((bmneg.notna()&(b.equity_total<=0)).sum()),'bm_neg vs not known ln_me',int((bmneg.notna()&~b.ln_me_known_at_signal).sum()),'not complete_ampliado',int((bmneg.notna()&~b.complete_ampliado).sum()))
f=pd.read_parquet(R+r"\data\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet",columns=['company_id','formation_date','mom_12_1','beta_capm']);f['formation_date']=pd.to_datetime(f.formation_date)
t=b.drop(columns=['mom_12_1','beta_capm']).merge(f,on=['company_id','formation_date'],how='left')
t['mom_v']=winsor_by_date(t.assign(mom_v=100*t.mom_12_1),'mom_v');t['beta_v']=winsor_by_date(t,'beta_capm')
ok=b.complete_mercado
print('limiar 5pp recalculado vs base: mom diff rows',int((t.mom_v-b.mom_pct_winsor).abs().gt(1e-9)[ok].sum()),'beta',int((t.beta_v-b.beta_capm_winsor).abs().gt(1e-9)[ok].sum()),'of',int(ok.sum()))
old=pd.read_parquet(R+r"\data\exports\mestrado_didatico_v12_2_20261017\base_principal.parquet",columns=['company_id','formation_date','ln_me','bm_winsor','market_value']);old['formation_date']=pd.to_datetime(old.formation_date)
c=b.merge(old,on=['company_id','formation_date'],how='left',suffixes=('','_old'));mk=c.capitalizacao_direitos_economicos&c.complete_mercado
print('ffconv marked mercado',int(mk.sum()),'ln_me_old NaN',int(c.ln_me_old[mk].isna().sum()),'bm_old NaN',int(c.bm_winsor_old[mk].isna().sum()))
# OOS table
o=pd.read_csv(E+r"\analises\fora_da_amostra_testes.csv");print(o[(o.minimo_treino==0)][['conjunto','modelo','alvo','n','datas','r2_fora','clark_west_t','ic_medio','ic_t','long_short_medio_pp','long_short_t']].round(3).to_string())
# within sd
for s,xs in [('basico',sets['basico'])]:
    dd=m[m['complete_'+s]].dropna(subset=[Y]+xs);W=demean(dd,xs,['company_id','formation_date']);print('within2way sd',W.std().round(3).to_dict())
dd=m[m.complete_mercado].dropna(subset=[Y]+xm);W=demean(dd,xm,['company_id','formation_date']);print('within2way sd mercado',W.std().round(3).to_dict())
