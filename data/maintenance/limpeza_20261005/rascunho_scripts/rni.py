import zipfile, io, polars as pl
R='data/research/round3/raw/'
def get(year, stmt, cd, scope='con'):
    z=zipfile.ZipFile(R+f'dfp_cia_aberta_{year}.zip')
    n=f'dfp_cia_aberta_{stmt}_{scope}_{year}.csv'
    df=pl.read_csv(io.BytesIO(z.read(n)),separator=';',encoding='latin1',infer_schema_length=0,quote_char=None)
    return df.filter(pl.col('CD_CVM').cast(pl.Int64)==cd)
for name,cd,year,prev,ini in [('RNI',20451,2018,2017,'2016-12-31'),('Schulz',14664,2019,2018,'2017-12-31')]:
    for scope in ['con','ind']:
        dfc=get(year,'DFC_MI',cd,scope).filter(pl.col('ORDEM_EXERC').str.contains('PEN'))
        a=dfc.filter(pl.col('CD_CONTA').is_in(['6.05.01','6.05.02','6.01.01.01'])).select('ID_DOC' if 'ID_DOC' in dfc.columns else 'DT_REFER','CD_CONTA','DT_INI_EXERC','DT_FIM_EXERC','VL_CONTA').rows()
        bpa=get(prev,'BPA',cd,scope).filter(pl.col('DT_FIM_EXERC')==ini).filter(pl.col('CD_CONTA').is_in(['1.01.01','1.01.02'])).select('CD_CONTA','VL_CONTA','ORDEM_EXERC').rows()
        dm=get(year,'DMPL',cd,scope).filter(pl.col('ORDEM_EXERC').str.contains('PEN')&pl.col('CD_CONTA').is_in(['5.01','5.07'])&(pl.col('COLUNA_DF').str.contains('Patrim')))
        dm=dm.select('CD_CONTA','DT_INI_EXERC','COLUNA_DF','VL_CONTA').rows()
        bpp=get(prev,'BPP',cd,scope).filter((pl.col('DT_FIM_EXERC')==ini)&(pl.col('CD_CONTA')=='2.03')).select('CD_CONTA','VL_CONTA','ORDEM_EXERC').rows()
        dre=get(year,'DRE',cd,scope).filter(pl.col('ORDEM_EXERC').str.contains('PEN')&pl.col('CD_CONTA').is_in(['3.01','3.11'])).select('CD_CONTA','DT_INI_EXERC','DT_FIM_EXERC','VL_CONTA').rows()
        print(name,scope,'DFC',a); print('  BPA ini',bpa); print('  DMPL',dm[:4]); print('  BPP 2.03 ini',bpp); print('  DRE',dre)
