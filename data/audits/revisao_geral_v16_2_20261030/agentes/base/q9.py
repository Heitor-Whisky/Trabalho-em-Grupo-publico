import json,sys,os,zipfile,io
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd,pyarrow.parquet as pq
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',240,'display.max_columns',70,'display.max_rows',300,'display.max_colwidth',70)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import ols,two_way,demean,winsor_by_date
from marketdata.estimation.models import in_sample
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'));sets=cfg['grid']['sets'];Y='return_future_pct_winsor'
# raw DFC of Magalu / Casas Bahia in DFP 2024
z=zipfile.ZipFile(R+r"\data\research\round3\raw\dfp_cia_aberta_2024.zip")
names=[n for n in z.namelist() if 'DFC_MI_con' in n or 'DFC_MD_con' in n]
print(names)
for n in names:
    d=pd.read_csv(io.BytesIO(z.read(n)),sep=';',encoding='latin-1',dtype=str)
    x=d[d.CD_CVM.isin(['22470','6505','06505'])&d.CD_CONTA.str.fullmatch(r'6\.01(\.01)?|6\.01\.0[12]\.\d{2}|6\.0[23]')].copy()
    x['v']=pd.to_numeric(x.VL_CONTA,errors='coerce')
    print(n,len(x))
    if len(x):
        y=x[x.CD_CONTA.isin(['6.01','6.01.01','6.01.02','6.02','6.03'])][['CD_CVM','ORDEM_EXERC','DT_INI_EXERC','DT_FIM_EXERC','CD_CONTA','DS_CONTA','v','ESCALA_MOEDA','VERSAO']]
        print(y.to_string())
        print(x[(x.ORDEM_EXERC.str.contains('LTIMO'))&x.CD_CONTA.str.startswith('6.01.02')].sort_values('v',key=abs,ascending=False).head(8)[['CD_CVM','CD_CONTA','DS_CONTA','v']].to_string())
# equity vs equity_total
a=pd.read_parquet(B+r"\observacoes_auditadas.parquet",columns=['company_id','formation_date','included_main','equity','equity_total'])
a=a[a.included_main];r=(a.equity_total/a.equity)
print('equity vs equity_total: finite',int(r.notna().sum()),'differ>0.1%',int(((r-1).abs()>.001).sum()),'differ>5%',int(((r-1).abs()>.05).sum()),'differ>20%',int(((r-1).abs()>.2).sum()),'firms>5%',a[(r-1).abs()>.05].company_id.nunique())
pdic=pd.read_parquet(R+r"\data\exports\v16_2_20261030\dicionario.parquet") if os.path.exists(R+r"\data\exports\v16_2_20261030\dicionario.parquet") else None
if pdic is not None: print(pdic[pdic.iloc[:,0].astype(str).isin(['equity','equity_total'])].iloc[:,:4].to_string())
# recursive demeaning IV (Moon-Phillips / Hjalmarsson): y and X forward-demeaned, instrument X backward-demeaned; date effects removed first
m=b[~b.formacao_2011].copy()
def rd(s,xs):
    d=m[m['complete_'+s]].dropna(subset=[Y]+xs).sort_values(['company_id','formation_date']).copy()
    cols=[Y]+xs
    Z=by=d[cols]-d.groupby('formation_date')[cols].transform('mean')
    Z=Z.assign(company_id=d.company_id)
    fw=[];bw=[];keep=[]
    for c,g in Z.groupby('company_id',sort=False):
        v=g[cols].to_numpy(float);T=len(v)
        if T<3: continue
        for t in range(1,T-1):           # needs past and future rows
            f=v[t]-v[t+1:].mean(axis=0)
            pb=v[t,1:]-v[:t+1,1:].mean(axis=0)
            fw.append(f);bw.append(pb);keep.append(g.index[t])
    F=np.array(fw);Bw=np.array(bw);yf=F[:,0];Xf=F[:,1:];
    b_iv=np.linalg.solve(Bw.T@Xf,Bw.T@yf);e=yf-Xf@b_iv
    # cluster by company on the moment
    dd=d.loc[keep];codes=pd.factorize(dd.company_id)[0];S=np.zeros((codes.max()+1,len(xs)));np.add.at(S,codes,Bw*e[:,None])
    A=np.linalg.inv(Bw.T@Xf);V=A@(S.T@S)@A.T
    codes2=pd.factorize(dd.formation_date)[0];S2=np.zeros((codes2.max()+1,len(xs)));np.add.at(S2,codes2,Bw*e[:,None]);V2=A@(S2.T@S2)@A.T
    Vp=np.diag(np.maximum(V,V2));
    return pd.DataFrame({'var':xs,'coef_rd':b_iv,'t_rd':b_iv/np.sqrt(Vp)}).round(3),len(F)
for s in ['basico','mercado']:
    r,n=rd(s,sets[s]);print(s,n);print(r.to_string())
# sector x date
for s in ['ampliado','mercado']:
    xs=sets[s];d=m[m['complete_'+s]].dropna(subset=[Y]+xs).copy()
    d['sd']=d.macro_sector.astype(str)+'|'+d.formation_date.astype(str)
    Z=d[[Y]+xs]-d.groupby('sd')[[Y]+xs].transform('mean')
    X=Z[xs].to_numpy();bb,e=ols(Z[Y].to_numpy(),X)
    se=two_way(X,e,d.company_id.to_numpy(),d.formation_date.to_numpy(),slice(0,len(xs)))[1]
    print(s,'macro-sector x date, t_duplo',{v:round(float(bb[i]/se[i]),2) for i,v in enumerate(xs)})
# delisting rows
x=pd.read_parquet(B+r"\cenarios_linhas_adicionais.parquet")
print(x.groupby('scenario').agg(n=('company_id','size'),c=('company_id','nunique'),mr=('return_future_pct','mean'),comp=('complete_ampliado','sum') if 'complete_ampliado' in x else ('company_id','size')))
xs=sets['ampliado'];d=m[m.complete_ampliado].dropna(subset=[Y]+xs)
for sc in ['deslistagem_menos_30','deslistagem_menos_100']:
    e=x[x.scenario==sc].copy();e['formation_date']=pd.to_datetime(e.formation_date)
    e=e[e.formation_date.dt.year>=2012].dropna(subset=[Y]+xs)
    dd=pd.concat([d[['company_id','formation_date',Y]+xs],e[['company_id','formation_date',Y]+xs]],ignore_index=True)
    r=pd.DataFrame(in_sample(dd,Y,xs));r['tp']=np.where(r.modelo=='fama_macbeth',r.t,r.t_duplo)
    print(sc,len(e),r[r.variavel.isin(['roa_pct_winsor','cfo_assets_pct_winsor'])][['modelo','variavel','coef','tp']].round(3).to_string())
print(open(B+r"\restricoes_gretl.inp",encoding='utf8').read()[:520])
scen=[s[0] for s in json.load(open(R+r"\examples\prepare_didactic_panel_v16_2.json",encoding='utf8'))['scenario_flags']]
print(len(scen),[s for s in scen if s not in cfg['grid']['samples']][:60])
print('non civil',int(b.non_civil_accounting_end.sum()))
