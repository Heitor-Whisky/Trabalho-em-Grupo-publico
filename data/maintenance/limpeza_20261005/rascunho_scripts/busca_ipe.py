import zipfile,io,sys,pandas as pd
E08='data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes'
cache={}
def ipe(a):
    if a not in cache:
        z=zipfile.ZipFile(f'{E08}/ipe_cia_aberta_{a}.zip'); n=[x for x in z.namelist() if x.endswith('.csv')][0]
        cache[a]=pd.read_csv(io.BytesIO(z.read(n)),sep=';',encoding='latin1',dtype=str)
    return cache[a]
def busca(cvms,ini,fim,cat='Fato|Comunicado|Aviso',kw=None):
    anos=range(int(ini[:4]),int(fim[:4])+1)
    for a in anos:
        d=ipe(str(a))
        r=d[d.Codigo_CVM.str.lstrip('0').isin(cvms)&d.Data_Entrega.between(ini,fim)&d.Categoria.str.contains(cat,na=False)]
        if kw: r=r[r.Assunto.fillna('').str.contains(kw,case=False)|r.Tipo.fillna('').str.contains(kw,case=False)]
        for _,x in r.sort_values('Data_Entrega').iterrows():
            print(' ',x.Codigo_CVM,x.Data_Entrega,x.Data_Referencia,x.Categoria[:12],'|',str(x.Tipo)[:20],'|',str(x.Assunto)[:100],'|',x.Protocolo_Entrega,'|',x.Link_Download.split('numProtocolo=')[1].split('&')[0])
for spec in sys.argv[1:]:
    cv,ini,fim,*kw=spec.split(':')
    print('##',spec)
    busca(cv.split(','),ini,fim,kw=kw[0] if kw else None)
