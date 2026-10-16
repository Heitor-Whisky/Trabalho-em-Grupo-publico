import pandas as pd, os, re
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',100)
S='C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/'
ipe=pd.read_pickle(S+'ipe.pkl')
ipe['cvm']=ipe.Codigo_CVM.str.zfill(6); ipe['de']=pd.to_datetime(ipe.Data_Entrega,errors='coerce')
pat=re.compile(r'incorpora|aquisi|combina[cç]|fus[aã]o|cis[aã]o|reorganiza|consuma|fechamento|conclu|closing|aliena[cç]|venda de|desinvest',re.I)
ipe=ipe[ipe.Categoria.isin(['Fato Relevante','Comunicado ao Mercado'])]
ipe=ipe[ipe.Assunto.fillna('').str.contains(pat)]
s=pd.read_csv(S+'saltos_incl.csv',parse_dates=['salto_ref'])
t=pd.read_csv(r'C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data\audits\revisao_v11_20261004\evidencias\E13_eventos_comparabilidade\triagem_saltos_ativo.csv',parse_dates=['ref_anterior','reference_date'])
s=s.merge(t[['company_id','reference_date','ref_anterior','ativo_anterior_mi','ativo_mi']],left_on=['company_id','salto_ref'],right_on=['company_id','reference_date'])
res=[]
for _,r in s.iterrows():
    cvm=r.company_id[-6:]
    g=ipe[(ipe.cvm==cvm)&(ipe.de>r.ref_anterior-pd.Timedelta(days=45))&(ipe.de<=r.salto_ref+pd.Timedelta(days=45))]
    res.append(dict(company_id=r.company_id,name=r['name'][:32],salto=r.salto_ref.date(),dln=r.dln,ativo=f"{r.ativo_anterior_mi:.0f}->{r.ativo_mi:.0f}",linhas=r.linhas_incluidas_alcancadas,n_fr=len(g),
        fr='; '.join((g.Data_Entrega+' '+g.Assunto.str.slice(0,70)).drop_duplicates().head(3))))
x=pd.DataFrame(res).sort_values('dln',key=abs,ascending=False)
print('saltos com FR/CM de M&A no IPE:', (x.n_fr>0).sum(), 'de', len(x), '; linhas incluidas alcançadas:', x[x.n_fr>0].linhas.sum(), 'de', x.linhas.sum())
print(x.to_string(index=False))
x.to_csv(S+'saltos_ipe.csv',index=False)
