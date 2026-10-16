import sys, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',30)
df=pd.read_parquet('cot.parquet')
tk=sys.argv[1].split(','); a=sys.argv[2]; b=sys.argv[3]
cols=['date','ticker','bdi_code','share_spec','isin','dist_number','open','high','low','close_raw','trades_count','quantity','volume','quote_factor','close_per_unit','source_line']
x=df[df.ticker.isin(tk)&(df.date>=a)&(df.date<=b)].sort_values(['ticker','date'])[cols]
print(x.to_string(index=False))
