import polars as pl
pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(60)
t=pl.read_csv('data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv',infer_schema_length=0).filter(pl.col('grupo')=='dinheiro')
SER=["data/research/serie_b3_20261002/series_b3.parquet","data/research/serie_b3_recuperadas_20261003/series_b3.parquet","data/research/serie_b3_v11_20261004/series_b3.parquet"]
syms=t['b3_symbol'].unique().to_list()
bars=pl.concat([pl.read_parquet(s).filter(pl.col('provider_symbol').is_in(syms)).with_columns(pl.lit(s.split('/')[2]).alias('src')) for s in SER],how='diagonal_relaxed')
print(bars.group_by('provider_symbol','src').len().sort('provider_symbol'))
# for each window, print bars with ex_marks or break in window
for r in t.iter_rows(named=True):
    b=bars.filter((pl.col('provider_symbol')==r['b3_symbol'])&(pl.col('date')>=pl.lit(r['entry']).str.to_date())&(pl.col('date')<=pl.lit(r['exit']).str.to_date())).unique(['date']).sort('date')
    x=b.filter((pl.col('ex_marks').fill_null('')!='')|pl.col('break_reason').is_not_null()|(pl.col('cash_per_share').fill_null(0)>0)|(pl.col('share_ratio').fill_null(1)!=1))
    print('==',r['company_id'],r['formation_date'],r['ticker'],r['entry'],r['exit'],'yahoo',r['return_yahoo_adj'],'n',b.height)
    print(x.select('date','close_raw','volume','dist_number','ex_marks','events','cash_per_share','share_ratio','break_reason','adjustment_segment').rows())
