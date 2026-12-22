"""E5ao, alertas novos: para cada companhia com alerta novo, o preço diário da camada (base_diaria) a até 10 pregões da data ex do evento do razão, a quantidade
da camada no dia, e as linhas do e04 (documento, emitidas, preço, me_documental) do mês do evento ao mês do alerta. Uso: e5ao_alertas.py <pacote_e5ao>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float("full")
c = pl.col
PB = sys.argv[1]
CASOS = [('BR_CVM_011215', '2016-06-06', '2016-05', '2017-03'), ('BR_CVM_011312', '2024-06-17', '2024-05', '2025-01'), ('BR_CVM_012319', '2013-05-02', '2013-04', '2014-09'),
         ('BR_CVM_016632', '2011-08-09', '2011-07', '2011-11'), ('BR_CVM_021725', '2017-01-23', '2016-12', '2017-03')]
bd = pl.read_parquet(PB + '/camada_dados/dados/base_diaria.parquet')
print('base_diaria:', bd.columns)
cd = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet').filter(c('finalidade') == 'mensal')
ev = pl.read_parquet(PB + '/dados/eventos_especie.parquet'); cam = pl.read_parquet(PB + '/camada_dados/dados/eventos.parquet')
for cid, dex, m0, m1 in CASOS:
    d = pl.lit(dex).str.to_date()
    print(f'\n##### {cid}, evento do razão em {dex}')
    print('eventos do razão da companhia:'); print(ev.filter(c('company_id') == cid).sort('data_ex'))
    print('eventos da camada da companhia:'); print(cam.filter(c('company_id') == cid).select('classe', 'data_ex', 'razao', 'label', 'fonte', 'status').sort('data_ex'))
    x = bd.filter(c('company_id') == cid).sort('data')
    i = x.with_row_index('_i').filter(c('data') >= d)['_i'].min()
    if i is not None:
        print('base_diaria a até 10 pregões da data ex:'); print(x.slice(max(i - 10, 0), 21).select('data', 'ticker', 'fechamento', 'quote_factor', 'evento_dia', 'razao_evento_dia', 'emitidas'))
    cols = [k for k in ('doc_ON', 'tipo_doc_ON', 'ref_efetiva_ON', 'emitidas_ON', 'circ_ON', 'p_ON', 'doc_PN', 'tipo_doc_PN', 'ref_efetiva_PN', 'emitidas_PN', 'circ_PN', 'p_PN',
                                 'me_ON', 'me_PN', 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_sem_curados') if k in cd.columns]
    print('e04, linhas mensais:'); print(cd.filter(c('company_id') == cid, c('ano_mes').is_between(pl.lit(m0), pl.lit(m1))).sort('ano_mes').select('ano_mes', *cols))
