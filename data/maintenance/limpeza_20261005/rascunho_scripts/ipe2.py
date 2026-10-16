import pandas as pd, os, re
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',120)
ipe=pd.read_pickle(r'C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\ipe.pkl')
ipe['cvm']=ipe.Codigo_CVM.str.zfill(6)
ipe['de']=pd.to_datetime(ipe.Data_Entrega,errors='coerce')
pat=re.compile(r'incorpora|aquisi|combina|fus[aã]o|cis[aã]o|reorganiza|consuma|fechamento|conclus|closing|aliena|venda|desconsolid|associa',re.I)
casos=[('020168','2014-06-30','2014-09-30'),('023485','2015-03-31','2015-06-30'),('018414','2020-03-31','2020-06-30'),('020168','2017-06-30','2017-09-30'),('023574','2014-09-30','2014-12-31'),('022500','2017-06-30','2017-09-30'),('018970','2015-09-30','2015-12-31'),('011975','2021-06-30','2021-09-30'),('006815','2014-09-30','2014-12-31'),('017914','2015-03-31','2015-06-30'),('027740','2020-06-30','2020-09-30'),('017671','2011-03-31','2011-06-30')]
for cvm,a,b in casos:
    a=pd.Timestamp(a)-pd.Timedelta(days=60); b=pd.Timestamp(b)+pd.Timedelta(days=30)
    g=ipe[(ipe.cvm==cvm)&(ipe.de>=a)&(ipe.de<=b)&(ipe.Categoria.isin(['Fato Relevante','Comunicado ao Mercado','Aviso aos Acionistas','Assembleia']))]
    g=g[g.Assunto.fillna('').str.contains(pat)|g.Tipo.fillna('').str.contains(pat)]
    print('=====',cvm, ipe[ipe.cvm==cvm].Nome_Companhia.iloc[-1] if (ipe.cvm==cvm).any() else '', a.date(), b.date())
    g=g.assign(A=g.Assunto.fillna("").str.slice(0,150)); print(g[["Data_Entrega","Categoria","A"]].drop_duplicates().head(14).to_string(index=False))
