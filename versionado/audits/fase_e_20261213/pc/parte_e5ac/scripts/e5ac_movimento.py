"""E5ac (revisão): as linhas em que movimento_sem_documento_razao muda."""
import sys, polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250)
c = pl.col; K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(sys.argv[1] + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(sys.argv[2] + '/dados/capitalizacao_documental.parquet')
J = A.select(*K, 'movimento_sem_documento_razao', 'movimento_sem_documento_data_prova', 'me_documental').join(
    B.select(*K, 'movimento_sem_documento_razao', 'movimento_sem_documento_data_prova', 'me_documental', 'tesouraria_da_serie_das_emitidas_ON', 'tesouraria_da_serie_das_emitidas_PN'), on=K, suffix='_b')
x = J.filter(~c('movimento_sem_documento_razao').eq_missing(c('movimento_sem_documento_razao_b')))
print(x); x.write_csv(sys.argv[3] + '/a_movimento_sem_documento_razao.csv')
