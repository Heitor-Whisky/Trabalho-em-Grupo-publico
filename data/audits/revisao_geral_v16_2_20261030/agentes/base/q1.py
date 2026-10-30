import json,sys
import pandas as pd,numpy as np
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',220,'display.max_columns',60,'display.max_rows',200,'display.max_colwidth',120)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
print(b.shape)
d=pd.read_parquet(B+r"\dicionario.parquet")
cfg=json.load(open(R+r"\examples\estimate_v16_2.json",encoding='utf8'))
print('--- flags')
for k,v in cfg['grid']['samples'].items():
    if v is None: continue
    if v not in b: print('MISSING',k,v); continue
    s=b[v]
    print(k,v,s.dtype,'true',int(s.fillna(False).astype(bool).sum()),'null',int(s.isna().sum()))
print('--- n by date')
b['fd']=pd.to_datetime(b.formation_date)
n=b.groupby('fd').agg(all=('company_id','size'),bas=('complete_basico','sum'),amp=('complete_ampliado','sum'),op=('complete_opcional','sum'),mer=('complete_mercado','sum'))
print(n.to_string())
for c in ['complete_basico','complete_ampliado','complete_opcional','complete_mercado']:
    print(c,b[c].sum(), b[c].dtype)
print(d[d.variable.str.startswith('complete_')][['variable','definition','formula','limitation']].to_string())
for v in ['formacao_2011','sinal_mercado_ajustado','capitalizacao_pos_documento','preco_abaixo_1','capitalizacao_direitos_economicos','capitalizacao_corrigida','preco_bruto_abaixo_1','liquidez_flexivel','historico_menor_que_um_ano','ativo_anterior_individual','contexto_restrito_superado','revisao_conhecida_nao_usada','market_value','market_value_date','mom_12_1','mom_end_date','beta_capm','ret_capm_pct','ret_ff3_pct','financial_debt_identified','equity_total','revenue_growth_pct','cfo_assets_pct','asset_turnover']:
    r=d[d.variable==v]
    print(v,'=>',r[['definition','formula','limitation']].to_dict('records') if len(r) else 'SEM DICIONARIO')
