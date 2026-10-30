import json,sys,os
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',60)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import ols,two_way,cluster_se,demean,student_p,nw_t,by_date_demeaned
from marketdata.estimation.models import fama_macbeth_slopes
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
E=R+r"\data\audits\estimacao_v16_2_20261030\v16_2"
b=pd.read_parquet(B+r"\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'))
sets=cfg['grid']['sets']
y='return_future_pct_winsor'
m=b[~b.formacao_2011]
# convergence + singletons
for s,xs in sets.items():
    d=m[m['complete_'+s]].dropna(subset=[y]+xs)
    cols=[y]+xs
    out=d[cols].astype(float).copy()
    it=0
    for it in range(1,3001):
        bef=out.copy()
        for key in ['company_id','formation_date']:
            out=out-out.groupby(d[key]).transform('mean')
        dd=np.nanmax(np.abs((out-bef).to_numpy()))
        if dd<1e-10: break
    W100=demean(d,cols,['company_id','formation_date'])
    gap=np.abs((W100-out).to_numpy()).max()
    cm=np.abs(W100.groupby(d.company_id).mean().to_numpy()).max()
    sz=d.groupby('company_id').size()
    print(s,'n',len(d),'cos',len(sz),'singletons',int((sz==1).sum()),'lt4',int((sz<4).sum()),'iters',it,'maxdiff demean_vs_conv',gap,'company mean left',cm)
g=pd.read_csv(E+r"\grade\dentro_da_amostra.csv")
print('grid rows',len(g),g.modelo.value_counts().to_dict())
print('specs',g.groupby(['amostra','winsorizacao','variante','dependente','conjunto']).ngroups,'adjusted',g.ep_duplo_ajustado.eq(True).sum())
print(g[g.ep_duplo_ajustado==True].groupby(['modelo','variavel']).size())
gg=g[g.modelo!='fama_macbeth']
print('share t_duplo>1.96 panel',round((gg.t_duplo.abs()>1.96).mean(),3),'FM',round((g[g.modelo=='fama_macbeth'].t.abs()>1.96).mean(),3))
print(g.assign(sig=np.where(g.modelo=='fama_macbeth',g.t.abs()>1.96,g.t_duplo.abs()>1.96)).groupby(['modelo','variavel']).sig.mean().unstack(0).round(2))
t=pd.read_csv(E+r"\analises\tabela_principal.csv")
print(len(t))
p=t.p_principal_student.to_numpy();n=len(p);o=np.argsort(p)
holm=np.maximum.accumulate((n-np.arange(n))*p[o]);bh=np.minimum.accumulate(((n/(np.arange(n,0,-1)))*p[o[::-1]]))[::-1]
r=t.iloc[o][['conjunto','modelo','variavel','coef','t_principal','p_principal_student']].copy();r['holm']=np.minimum(holm,1);r['bh']=np.minimum(bh,1);print(r.head(18).to_string())
print('sig raw',(p<.05).sum(),'BH<.05',(r.bh<.05).sum(),'Holm<.05',(r.holm<.05).sum())
print(t[t.conjunto=='mercado'][['modelo','variavel','coef','t_principal','t','r2','r2_incremental']].to_string())
print(pd.read_csv(E+r"\analises\magnitudes.csv").query("modelo=='efeitos_fixos_companhia_data'")[['conjunto','variavel','coef','dp_dentro_da_data','efeito_1dp_pp']].to_string())
# Nickell placebo
d=m[m.complete_mercado].dropna(subset=[y]+sets['mercado']).copy().sort_values(['company_id','formation_date'])
print('T medio',d.groupby('company_id').size().mean(),'mediana',d.groupby('company_id').size().median())
rng=np.random.default_rng(1)
codes=pd.factorize(d.company_id)[0];dates=pd.factorize(d.formation_date,sort=True)[0];T=dates.max()+1;N=codes.max()+1
sim=pd.DataFrame({'company_id':codes,'formation_date':dates})
res=[]
for rep in range(200):
    mk=rng.normal(0,.15,T);eps=rng.normal(0,.25,(N,T));r_=mk[None,:]+eps
    lnme=np.concatenate([np.zeros((N,1)),np.cumsum(r_,axis=1)[:,:-1]],axis=1)+rng.normal(0,2,(N,1))
    sim['y']=100*r_[codes,dates];sim['x']=lnme[codes,dates]
    W=demean(sim,['y','x'],['company_id','formation_date'])
    X=W[['x']].to_numpy();bb,e=ols(W.y.to_numpy(),X)
    se2=two_way(X,e,codes,dates,slice(0,1))[1][0]
    res.append((bb[0],bb[0]/se2))
res=np.array(res);print('placebo FE ln_me coef mean',res[:,0].mean().round(2),'sd',res[:,0].std().round(2),'t mean',res[:,1].mean().round(2),'frac t<-1.96',(res[:,1]<-1.96).mean())
