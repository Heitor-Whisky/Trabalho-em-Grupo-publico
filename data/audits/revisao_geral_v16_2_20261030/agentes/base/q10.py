import json,sys,os,zipfile,io
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',80)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import ols,two_way,demean
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'));sets=cfg['grid']['sets'];Y='return_future_pct_winsor'
for yr,zp in [(2024,R+r"\data\research\round3\raw\dfp_cia_aberta_2024.zip")]:
    z=zipfile.ZipFile(zp)
    for n in [n for n in z.namelist() if 'DFC_MI_con' in n or 'DFC_MD_con' in n]:
        d=pd.read_csv(io.BytesIO(z.read(n)),sep=';',encoding='latin-1',dtype=str)
        d['cvm']=d.CD_CVM.str.lstrip('0')
        x=d[d.cvm.isin(['22470','6505'])].copy();x['v']=pd.to_numeric(x.VL_CONTA,errors='coerce')
        print(n,len(x),sorted(x.DENOM_CIA.unique()) if len(x) else '')
        if len(x):
            print(x[x.CD_CONTA.isin(['6.01','6.01.01','6.01.02','6.02','6.03'])][['cvm','ORDEM_EXERC','DT_FIM_EXERC','CD_CONTA','DS_CONTA','v','ESCALA_MOEDA','VERSAO']].to_string())
            print(x[x.ORDEM_EXERC.str.startswith('\xdaLTIMO')|x.ORDEM_EXERC.str.contains('LTIMO')][x.CD_CONTA.str.match(r'6\.01\.0[12]\.')].sort_values('v',key=abs,ascending=False).head(10)[['cvm','CD_CONTA','DS_CONTA','v']].to_string())
m=b[~b.formacao_2011].copy()
xs=sets['mercado'];d=m[m.complete_mercado].dropna(subset=[Y]+xs).sort_values(['company_id','formation_date']).copy()
# past-only firm demeaning: each regressor minus its own expanding mean of strictly earlier rows (min 8 earlier rows), date effects
pd_=d.copy()
for x in xs:
    past=d.groupby('company_id')[x].transform(lambda s:s.shift().expanding(min_periods=8).mean())
    pd_[x+'_po']=d[x]-past
xp=[x+'_po' for x in xs]
q=pd_.dropna(subset=xp)
Z=q[[Y]+xp]-q.groupby('formation_date')[[Y]+xp].transform('mean')
X=Z[xp].to_numpy();bb,e=ols(Z[Y].to_numpy(),X)
se=two_way(X,e,q.company_id.to_numpy(),q.formation_date.to_numpy(),slice(0,len(xs)))[1]
print('past-only demean n',len(q),{v:(round(float(bb[i]),3),round(float(bb[i]/se[i]),2)) for i,v in enumerate(xs)})
# same rows, full-sample FE for comparison
W=demean(q,[Y]+xs,['company_id','formation_date']);X2=W[xs].to_numpy();b2,e2=ols(W[Y].to_numpy(),X2)
se2=two_way(X2,e2,q.company_id.to_numpy(),q.formation_date.to_numpy(),slice(0,len(xs)))[1]
print('FE same rows',{v:(round(float(b2[i]),3),round(float(b2[i]/se2[i]),2)) for i,v in enumerate(xs)})
# permutation placebo: within-firm permuted date-demeaned returns; ln_me rebuilt from the permuted returns
d['r']=d.return_future_pct_winsor;mt=d.groupby('formation_date').r.transform('mean');d['res']=d.r-mt
codes=pd.factorize(d.company_id)[0];dates=pd.factorize(d.formation_date,sort=True)[0]
rng=np.random.default_rng(7);res=[]
idx=[np.flatnonzero(codes==i) for i in range(codes.max()+1)]
start=d.groupby('company_id').ln_me.transform('first').to_numpy()
for rep in range(200):
    r=d.res.to_numpy().copy()
    for ix in idx:r[ix]=r[rng.permutation(ix)]
    ys=mt.to_numpy()+r
    x=np.zeros(len(d))
    for ix in idx:
        lr=np.log1p(np.clip(ys[ix],-99,None)/100)
        x[ix]=start[ix]+np.r_[0,np.cumsum(lr)[:-1]]
    f=pd.DataFrame({'company_id':codes,'formation_date':dates,'y':ys,'x':x})
    W=demean(f,['y','x'],['company_id','formation_date']);X=W[['x']].to_numpy();c,e=ols(W.y.to_numpy(),X)
    s=two_way(X,e,codes,dates,slice(0,1))[1][0];res.append((c[0],c[0]/s))
res=np.array(res);print('perm placebo coef mean',res[:,0].mean().round(2),'sd',res[:,0].std().round(2),'t mean',res[:,1].mean().round(2),'t sd',res[:,1].std().round(2),'frac t<-1.96',(res[:,1]<-1.96).mean(),'frac t<-3.87',(res[:,1]<-3.87).mean())
