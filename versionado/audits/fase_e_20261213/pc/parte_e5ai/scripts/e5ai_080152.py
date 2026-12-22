"""E5ai item C: linhas da 080152 (grupamento só na UNT em 18/03/2020, sem par em ON ou PN) cujo intervalo de projeção da PN passa pela data ex, sem filtro de n_eventos.
Uso: e5ai_080152.py <pacote_e5ai>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(220)
c = pl.col
cd = pl.read_parquet(sys.argv[1] + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_080152')
dx = pl.date(2020, 3, 18)
s = cd.with_columns(c('ref_efetiva_PN').cast(pl.Date)).filter(((c('ref_efetiva_PN') < dx) & (dx <= c('d'))) | ((c('d') < dx) & (dx <= c('ref_efetiva_PN'))))
print('linhas com 18/03/2020 no intervalo de projeção da PN:', s.height)
print(s.select('ano_mes', 'finalidade', 'd', c('doc_PN').cast(pl.Utf8), 'ref_efetiva_PN', 'emitidas_PN', 'n_eventos_PN', 'estado_PN', 'q_PN', 'me_PN'))
print(cd.filter(c('ano_mes').is_between(pl.lit('2019-12'), pl.lit('2020-07'))).select('ano_mes', 'finalidade', c('doc_PN').cast(pl.Utf8), 'ref_efetiva_PN', 'emitidas_PN', 'n_eventos_PN', 'estado_PN').sort('finalidade', 'ano_mes'))
