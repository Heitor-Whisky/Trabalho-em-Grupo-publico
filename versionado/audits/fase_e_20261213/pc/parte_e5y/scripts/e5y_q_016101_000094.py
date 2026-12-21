import sys, polars as pl; c=pl.col
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(40)
L='C:/motor_execucoes/ff3_pacote_v2_25_e5y2/dados/'; C='C:/motor_execucoes/ff3_pacote_v2_25_e5y2_controle/dados/'
K=['company_id','finalidade','ano_mes']
cc=pl.read_parquet(C+'capitalizacao_documental.parquet'); cl=pl.read_parquet(L+'capitalizacao_documental.parquet')
g=lambda t: t.filter(c('company_id')=='BR_CVM_016101', c('ano_mes').is_in(['2025-05','2025-06','2025-07','2025-08']), c('finalidade')=='mensal').sort('ano_mes')
a,b=g(cc),g(cl)
for col in cc.columns:
    va,vb=a[col].to_list(),b[col].to_list()
    if va!=vb: print(col, va, '|', vb)
E=pl.read_parquet(L+'acoes_docs_emitidas.parquet'); EC=pl.read_parquet(C+'acoes_docs_emitidas.parquet')
print(E.filter(c('company_id')=='BR_CVM_016101', c('data_ref')>=pl.date(2024,9,1)).select('especie','tipo_doc','doc_id','versao','data_ref','data_pub','emitidas_no_documento','emitidas','base_do_documento','data_ref_efetiva').sort('especie','data_ref','data_pub'))
for t in ('acoes_docs_emitidas_temporal','acoes_docs_tesouraria_temporal','reconciliacao_quantidades'):
    x=pl.read_parquet(C+t+'.parquet').filter(c('company_id')=='BR_CVM_016101'); y=pl.read_parquet(L+t+'.parquet').filter(c('company_id')=='BR_CVM_016101')
    print(t, x.height, y.height); print(pl.concat([x.join(y,on=x.columns,how='anti').with_columns(pl.lit('so_controle').alias('lado')), y.join(x,on=x.columns,how='anti').with_columns(pl.lit('so_ligada').alias('lado'))]))
print(E.filter(c('company_id')=='BR_CVM_000094', c('data_ref')>=pl.date(2013,3,1), c('data_ref')<=pl.date(2015,6,30)).select('especie','tipo_doc','doc_id','versao','data_ref','data_pub','emitidas_no_documento','emitidas','base_do_documento','data_ref_efetiva').sort('especie','data_ref','data_pub'))
led=pl.read_parquet(L+'eventos_ledger.parquet'); print(led.filter(c('company_id')=='BR_CVM_000094', c('data_ex')>=pl.date(2012,1,1), c('data_ex')<=pl.date(2015,12,31)))
fl=pl.read_parquet(L+'acoes_docs_fluxos.parquet'); print(fl.filter(c('company_id')=='BR_CVM_000094').head(30))
