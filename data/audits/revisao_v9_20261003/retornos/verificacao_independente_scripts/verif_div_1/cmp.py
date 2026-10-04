import sys, polars as pl, datetime as dt
pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_rows(60)
Y=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data\research\precos_yahoo_20261003\precos.parquet"
def cmp(ysym, qt, d0, d1):
    yf=pl.scan_parquet(Y).filter((pl.col('provider_symbol')==ysym)&pl.col('date').is_between(d0,d1)).select('date','open','high','low','close','adjusted_close','volume').collect()
    q=pl.read_parquet('quotes.parquet').filter(pl.col('ticker').is_in(qt.split(','))&pl.col('date').is_between(d0,d1)).select('date','ticker',pl.col('open').alias('q_open'),pl.col('high').alias('q_high'),pl.col('low').alias('q_low'),'close_raw','quote_factor','quantity','share_spec','dist_number','bdi_code')
    j=q.join(yf,on='date',how='full',coalesce=True).sort('date').with_columns((pl.col('close_raw')/pl.col('quote_factor')/pl.col('close')).alias('pr'),(pl.col('volume')/pl.col('quantity')).alias('vr'),(pl.col('adjusted_close')/pl.col('close')).alias('adj/close'))
    print(j)
if __name__=='__main__':
    cmp(sys.argv[1], sys.argv[2], dt.date.fromisoformat(sys.argv[3]), dt.date.fromisoformat(sys.argv[4]))
