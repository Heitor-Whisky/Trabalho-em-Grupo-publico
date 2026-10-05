import polars as pl
ROOT=r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
CH=ROOT+"/data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
cases=[("BRAP3","2014-04-01","2014-06-30"),("BRAP3","2020-10-01","2021-01-04"),("CSNA3","2013-10-01","2014-01-02"),("VLID3","2025-01-02","2025-03-31"),("TPIS3","2023-04-03","2023-06-30"),("LEVE3","2014-04-01","2014-06-30"),("CYRE3","2015-04-01","2015-06-30"),("GRND3","2017-04-03","2017-06-30"),("HBOR3","2026-01-02","2026-03-31"),("LUPA3","2014-07-01","2014-09-30")]
for tk,en,ex in cases:
    yrs=sorted({int(en[:4]),int(ex[:4])})
    df=pl.concat([pl.scan_parquet(CH.format(y)).filter(pl.col('ticker')==tk).select(['date','bdi_code','market_type_code','close_per_unit','quantity','share_spec','dist_number']).collect() for y in yrs]).with_columns(pl.col('date').cast(pl.Utf8)).sort('date')
    df=df.with_columns(pl.col('date').str.replace_all('-','').alias('d8'))
    w=df.filter((pl.col('d8')>en.replace('-',''))&(pl.col('d8')<=ex.replace('-','')))
    w=w.with_columns(pl.col('dist_number').diff().alias('dd'), pl.col('share_spec').str.slice(4,4).str.strip_chars().alias('mark'))
    ev=w.filter((pl.col('dd')!=0)|(pl.col('mark').str.starts_with('E')))
    print(tk,en,ex,'pregoes',w.height,'mkt',w['market_type_code'].unique().to_list(),'bdi',w['bdi_code'].unique().to_list())
    for r in ev.iter_rows(named=True): print('   ',r['date'],r['share_spec'],r['dist_number'],r['dd'],r['close_per_unit'])
