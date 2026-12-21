import sys, polars as pl; c=pl.col
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(40)
L='C:/motor_execucoes/ff3_pacote_v2_25_e5y2/dados/'; C='C:/motor_execucoes/ff3_pacote_v2_25_e5y2_controle/dados/'
E=pl.read_parquet(L+'acoes_docs_emitidas.parquet'); led=pl.read_parquet(L+'eventos_ledger.parquet')
for cid,a,b in (('BR_CVM_011258','2009-06-01','2011-12-31'),('BR_CVM_021091','2020-06-01','2023-12-31'),('BR_CVM_021490','2022-01-01','2025-12-31')):
    print('\n##',cid); print(led.filter(c('company_id')==cid, c('data_ex')>=pl.lit(a).str.to_date(), c('data_ex')<=pl.lit(b).str.to_date()).select('classe','data_ex','label','razao','fontes','data_aprovacao'))
    print(E.filter(c('company_id')==cid, c('especie')=='ON', c('data_ref')>=pl.lit(a).str.to_date(), c('data_ref')<=pl.lit(b).str.to_date()).select('tipo_doc','doc_id','versao','data_ref','data_pub','emitidas_no_documento','emitidas','base_do_documento','data_ref_efetiva','fator_para_base_anterior').sort('data_ref','data_pub'))
K=['company_id','finalidade','ano_mes']
cc=pl.read_parquet(C+'capitalizacao_documental.parquet'); cl=pl.read_parquet(L+'capitalizacao_documental.parquet')
g=lambda t: t.filter(c('company_id')=='BR_CVM_016101', c('ano_mes')>='2025-04', c('ano_mes')<='2025-09')
x=g(cc).join(g(cl),on=K,suffix='_lig')
cols=[z for z in cc.columns if z not in K]
print(x.select(*K,*[z for s in cols for z in (s,s+'_lig') if z in x.columns]).transpose(include_header=True))
