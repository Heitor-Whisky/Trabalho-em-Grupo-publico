import zipfile, io, hashlib, polars as pl, collections
R='data/raw/cvm/'
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
print('dfp2023', sha(R+'dfp/dfp_cia_aberta_2023.zip'))
print('itr2023', sha(R+'itr/itr_cia_aberta_2023.zip'))
def load(zp, prefix, cd='021148'):
    z=zipfile.ZipFile(zp); out=[]
    for n in z.namelist():
        if not n.startswith(prefix) or not n.endswith('.csv'): continue
        if not any(t in n for t in ['_BPA_','_BPP_','_DRE_','_DFC_MI_','_DFC_MD_']): continue
        if n == f'{prefix}_cia_aberta_2023.csv': continue
        st=n.replace(f'{prefix}_cia_aberta_','').replace('_2023.csv','')
        df=pl.read_csv(io.BytesIO(z.read(n)),separator=';',encoding='latin1',infer_schema_length=0)
        if 'CD_CONTA' not in df.columns: continue
        df=df.filter(pl.col('CD_CVM').str.strip_chars().str.zfill(6)==cd)
        if df.height: out.append(df.with_columns(pl.lit(st).alias('st')))
    idx=pl.read_csv(io.BytesIO(z.read(f'{prefix}_cia_aberta_2023.csv')),separator=';',encoding='latin1',infer_schema_length=0).filter(pl.col('CD_CVM').str.zfill(6)==cd)
    return pl.concat(out,how='diagonal_relaxed'), idx
d,di=load(R+'dfp/dfp_cia_aberta_2023.zip','dfp')
i,ii=load(R+'itr/itr_cia_aberta_2023.zip','itr')
print(di.select('DT_REFER','CATEG_DOC','ID_DOC','DT_RECEB','VERSAO'))
print(ii.select('DT_REFER','CATEG_DOC','ID_DOC','DT_RECEB','VERSAO'))
a=d.filter(pl.col('DT_REFER')=='2023-03-31'); b=i.filter(pl.col('DT_REFER')=='2023-03-31')
print('rows dfp-0331',a.height,'itr-0331',b.height)
def key(df): 
    return df.with_columns(pl.when(pl.col('st').str.contains('_con')).then(pl.lit('con')).otherwise(pl.lit('ind')).alias('esc'), pl.col('st').str.replace('_con|_ind','').alias('q'))
a=key(a); b=key(b)
for q in ['DRE','BPA','BPP','DFC_MI','DFC_MD']:
  for esc in ['con','ind']:
    for ordem in ['ÚLTIMO']:
      x=a.filter((pl.col('q')==q)&(pl.col('esc')==esc)&(pl.col('ORDEM_EXERC')==ordem))
      y=b.filter((pl.col('q')==q)&(pl.col('esc')==esc)&(pl.col('ORDEM_EXERC')==ordem))
      if not x.height and not y.height: continue
      j=x.select('CD_CONTA','VL_CONTA','DT_INI_EXERC' if 'DT_INI_EXERC' in x.columns else 'DT_FIM_EXERC').join(y.select('CD_CONTA','VL_CONTA'),on='CD_CONTA',how='full',suffix='_itr')
      eq=j.filter(pl.col('VL_CONTA').cast(pl.Float64)==pl.col('VL_CONTA_itr').cast(pl.Float64)).height
      ms=collections.Counter(float(v) for v in x['VL_CONTA'] if float(v)!=0)==collections.Counter(float(v) for v in y['VL_CONTA'] if float(v)!=0)
      print(q,esc,ordem,'dfp',x.height,'itr',y.height,'iguais por conta',eq,'multiconjunto nao-nulo igual',ms)
for code in ['3.01','6.01','1','2.03']:
  for esc in ['con']:
    print(code, a.filter((pl.col('CD_CONTA')==code)&(pl.col('esc')==esc)&(pl.col('ORDEM_EXERC')=='ÚLTIMO')).select('st','VL_CONTA','DS_CONTA').rows(), b.filter((pl.col('CD_CONTA')==code)&(pl.col('esc')==esc)&(pl.col('ORDEM_EXERC')=='ÚLTIMO')).select('st','VL_CONTA','DS_CONTA').rows())
# DFC scrambled? show 6.01.. in both
x=a.filter((pl.col('q')=='DFC_MI')&(pl.col('esc')=='con')&(pl.col('ORDEM_EXERC')=='ÚLTIMO')).select('CD_CONTA','DS_CONTA','VL_CONTA').head(8)
y=b.filter((pl.col('q')=='DFC_MI')&(pl.col('esc')=='con')&(pl.col('ORDEM_EXERC')=='ÚLTIMO')).select('CD_CONTA','DS_CONTA','VL_CONTA').head(8)
print(x.rows()); print(y.rows())
# revenue growth: 3.01 con YTD
rev=i.filter((pl.col('st')=='DRE_con')&(pl.col('CD_CONTA')=='3.01')).select('DT_REFER','ORDEM_EXERC','DT_INI_EXERC','DT_FIM_EXERC','VL_CONTA')
print(rev.sort('DT_REFER','DT_INI_EXERC').rows())
