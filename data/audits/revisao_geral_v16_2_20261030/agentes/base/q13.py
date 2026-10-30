import json,sys,os
os.environ['MKL_THREADING_LAYER']='sequential'
sys.dont_write_bytecode=True
import numpy as np,pandas as pd
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',220,'display.max_columns',30)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
sys.path.insert(0,R)
from marketdata.estimation.core import winsor_by_date
from marketdata.estimation.models import in_sample
b=pd.read_parquet(R+r"\data\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet");b['formation_date']=pd.to_datetime(b.formation_date)
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'));xs=cfg['grid']['sets']['mercado'];Y='return_future_pct_winsor'
d=b[~b.formacao_2011&b.complete_mercado].dropna(subset=[Y]+xs).copy()
d['lnbm']=np.log(d.bm);d['lnbm_w']=winsor_by_date(d,'lnbm')
x2=[('lnbm_w' if v=='bm_winsor' else v) for v in xs]
x3=[v for v in x2 if v!='ln_assets']
for lab,x in [('bm nivel',xs),('ln bm',x2),('ln bm sem ln_assets',x3)]:
    r=pd.DataFrame(in_sample(d,Y,x));r['tp']=np.where(r.modelo=='fama_macbeth',r.t,r.t_duplo)
    print(lab);print(r[r.variavel.isin(['bm_winsor','lnbm_w','ln_me','ln_assets'])&(r.modelo!='efeitos_fixos_companhia_data')][['modelo','variavel','coef','tp']].round(3).to_string())
