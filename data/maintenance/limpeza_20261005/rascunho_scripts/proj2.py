import pandas as pd, numpy as np, pyarrow.parquet as pq, os, glob, polars as pl
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',300); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
nov={'BR_CVM_025011':'SOMA3','BR_CVM_025640':'AESB3','BR_CVM_026620':'AURE3'}
fs=sorted(glob.glob('data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_*.parquet'))
lf=pl.concat([pl.scan_parquet(f).select(['date','ticker','bdi_code']) for f in fs],how='vertical_relaxed')
x=lf.filter(pl.col('ticker').is_in(list(nov.values()))&(pl.col('bdi_code')=='02')).group_by('ticker').agg(pl.col('date').min().alias('ini'),pl.col('date').max().alias('fim')).collect().to_pandas()
print(x)
d=pq.read_table('data/audits/v11_20261004/documents_v11.parquet',columns=['company_id','reference_date','filing_date','receipt_dates']).to_pandas()
d=d[d.company_id.isin(nov)]
d['reference_date']=pd.to_datetime(d.reference_date); d['filing_date']=pd.to_datetime(d.filing_date)
print(d[['receipt_dates']].head(3))
EV={'BR_CVM_025011':[('E13-SOMA-2021','2021-09-17')],'BR_CVM_025640':[('EVT021','2021-03-26')],'BR_CVM_026620':[('E13-AURE-2022','2022-02-03'),('EVT029','2024-10-31')]}
rows=[]
for cid,t in nov.items():
    ini=pd.Timestamp(x.loc[x.ticker==t,'ini'].iloc[0]); fim=pd.Timestamp(x.loc[x.ticker==t,'fim'].iloc[0])
    g=d[d.company_id==cid].groupby('reference_date',as_index=False).filing_date.min()
    for f in pd.date_range('2011-06-30','2026-06-30',freq='QE'):
        k=g[g.filing_date<=f]
        if k.empty: continue
        R=k.reference_date.max()
        if (f-R).days>200: continue
        trad = (f>=ini) and (f<fim)
        for ev,dd in EV[cid]:
            dd=pd.Timestamp(dd)
            inic=pd.Timestamp(R.year-1,1,1)
            c=inic<dd<=R; n=R-pd.DateOffset(years=1)<dd<=R
            if c or n: rows.append(dict(company_id=cid,formation_date=f,R=R,ev=ev,c=c,n=n,negocia=trad))
r=pd.DataFrame(rows)
agg=r.groupby(['company_id','formation_date']).agg(R=('R','first'),c=('c','any'),n=('n','any'),ev=('ev','; '.join),negocia=('negocia','first')).reset_index()
a=pd.read_csv('data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/alertas_comparabilidade.csv',parse_dates=['formation_date','reference_date'])
a=a[a.origem=='v11_projecao']
m=agg.merge(a,on=['company_id','formation_date'],how='outer',indicator=True)
print(m._merge.value_counts())
print(m[(m._merge!='both')|(m.c!=m.quebra_comparabilidade_crescimento)|(m.n!=m.quebra_comparabilidade_nivel)|(m.R!=m.reference_date)][['company_id','formation_date','R','reference_date','c','n','quebra_comparabilidade_crescimento','quebra_comparabilidade_nivel','ev','negocia','_merge']])
