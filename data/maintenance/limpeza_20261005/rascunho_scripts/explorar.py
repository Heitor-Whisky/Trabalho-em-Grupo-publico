import pandas as pd, numpy as np
pd.set_option('display.width',260); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',500)
y=pd.read_parquet('data/research/precos_yahoo_v11_20261004/precos.parquet', columns=['provider_symbol','date','close','adjusted_close','volume'])
y['date']=pd.to_datetime(y['date']).dt.strftime('%Y-%m-%d')
s=pd.read_parquet('data/research/serie_b3_20261002/series_b3.parquet')
s['date']=pd.to_datetime(s['date']).dt.strftime('%Y-%m-%d')
def show(sym, a, b):
    yy=y[(y.provider_symbol==sym+'.SA')&(y.date.between(a,b))].set_index('date')
    ss=s[(s.provider_symbol==sym+'.B3')&(s.date.between(a,b))].set_index('date')
    df=ss[['close','close_raw','volume','cash_per_share','share_ratio','events','ex_marks','break_reason','adjustment_segment','adjusted_close']].join(yy[['close','adjusted_close','volume']].rename(columns=lambda c:'y_'+c), how='outer')
    df['y_ratio']=df.y_adjusted_close/df.y_close
    df['y_fac']=df.y_ratio/df.y_ratio.shift(1)
    df['b_ratio']=df.adjusted_close/df.close
    df['b_fac']=df.b_ratio/df.b_ratio.shift(1)
    return df
import sys
sym,a,b=sys.argv[1:4]
df=show(sym,a,b)
print(df.to_string())
