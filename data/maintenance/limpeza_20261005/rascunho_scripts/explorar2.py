import polars as pl, math
pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(60)
t=pl.read_csv('data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv',infer_schema_length=0).filter(pl.col('grupo')=='dinheiro')
K=['company_id','formation_date']
f=pl.read_parquet('data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet').with_columns(pl.col('formation_date').cast(pl.String))
f0=pl.read_parquet('data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet').with_columns(pl.col('formation_date').cast(pl.String))
x=t.select(K+['ticker','provider_symbol']).join(f.select(K+['entry','exit','entry_close','exit_close','entry_adjusted','exit_adjusted','return_yahoo_adj','return_status','return_correction_type','entry_traded','exit_traded','entry_price_source']),on=K,how='left')
x=x.join(f0.select(K+[pl.col('return_yahoo_adj').alias('r0'),pl.col('provider_symbol').alias('ps0')]),on=K,how='left')
print(x.select('ticker','formation_date','entry','exit','entry_close','exit_close','return_yahoo_adj','r0').rows())
y=pl.read_parquet('data/research/precos_yahoo_v11_20261004/precos.parquet').filter(pl.col('provider_symbol').is_in(x['provider_symbol'].unique().to_list()))
y=y.sort('provider_symbol','date').with_columns((pl.col('adjusted_close')/pl.col('close')).alias('r')).with_columns(
  (pl.col('close').shift(1).over('provider_symbol')*(1-pl.col('r').shift(1).over('provider_symbol')/pl.col('r'))).alias('D_y'),
  pl.col('close').shift(1).over('provider_symbol').alias('prev'))
y.write_parquet(r'''C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/yahoo.parquet''')
for r in x.iter_rows(named=True):
    yy=y.filter((pl.col('provider_symbol')==r['provider_symbol'])&(pl.col('date')>r['entry'])&(pl.col('date')<=r['exit'])&(pl.col('D_y').abs()>1e-6))
    print(r['ticker'],r['formation_date'],[(str(a),round(b,6),c) for a,b,c in yy.select('date','D_y','prev').rows()])
