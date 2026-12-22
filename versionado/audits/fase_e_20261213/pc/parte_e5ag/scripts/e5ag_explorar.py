"""E5ag: amostras das tabelas para os itens D, E e F (e para conhecer as colunas). Uso: e5ag_explorar.py <pacote>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(50)
c = pl.col
PB = sys.argv[1]
r = lambda n: pl.read_parquet(f'{PB}/dados/{n}.parquet')
EM, TE, FL, EV = r('acoes_docs_emitidas'), r('acoes_docs_tesouraria'), r('acoes_docs_fluxos'), r('eventos_ledger')
for n, x in (('emitidas', EM), ('tesouraria', TE), ('fluxos', FL), ('eventos', EV)):
    print(n, x.shape); print(x.head(2))
print('### D: 020931 tesouraria doc 32740'); print(TE.filter((c('company_id') == 'BR_CVM_020931') & (c('doc_id').cast(pl.Utf8) == '32740')))
print(EM.filter((c('company_id') == 'BR_CVM_020931') & (c('doc_id').cast(pl.Utf8) == '32740')))
print('### E: 021180 docs 124791 e 131109'); print(EM.filter((c('company_id') == 'BR_CVM_021180') & c('doc_id').cast(pl.Utf8).is_in(['124791', '131109'])))
print('### F: 016101 doc 148981'); print(EM.filter((c('company_id') == 'BR_CVM_016101') & (c('doc_id').cast(pl.Utf8) == '148981')))
print(EV.filter(c('company_id') == 'BR_CVM_016101'))
