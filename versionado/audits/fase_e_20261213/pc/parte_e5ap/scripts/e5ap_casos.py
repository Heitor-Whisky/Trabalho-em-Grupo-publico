"""E5ap, casos: 012319 (âncoras de 2016 a 2022 e aumentos do FRE na camada, 2018 a 2019) e 011070 (alerta novo de 09/2015: eventos do razão, preços diários e e04).
Uso: e5ap_casos.py <pacote_e5ap>"""
import sys
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float("full")
c = pl.col
PP = sys.argv[1]
CA = pl.read_parquet(PP + '/camada_dados/referencia/conferencia_ancoras.parquet')
print('012319, conferencia_ancoras (todas):'); print(CA.filter(c('company_id') == 'BR_CVM_012319').sort('data'))
fa = pl.read_parquet(PP + '/camada_dados/dados/fre_aumento.parquet')
print('fre_aumento colunas:', fa.columns)
print(fa.filter(c(fa.columns[0]).cast(pl.Utf8).str.contains('012319') | pl.any_horizontal(c(k).cast(pl.Utf8).str.contains('012319') for k in fa.columns if fa.schema[k] == pl.Utf8)))
ev = pl.read_parquet(PP + '/dados/eventos_especie.parquet')
print('\n011070, eventos do razão:'); print(ev.filter(c('company_id') == 'BR_CVM_011070').sort('data_ex'))
cam = pl.read_parquet(PP + '/camada_dados/dados/eventos.parquet')
print('011070, eventos da camada:'); print(cam.filter(c('company_id') == 'BR_CVM_011070').select('classe', 'data_ex', 'razao', 'label', 'fonte', 'status').sort('data_ex', nulls_last=True))
bd = pl.read_parquet(PP + '/camada_dados/dados/base_diaria.parquet')
print('011070, base_diaria 2015-08-10 a 2015-10-05:'); print(bd.filter(c('company_id') == 'BR_CVM_011070', c('data').is_between(date(2015, 8, 10), date(2015, 10, 5))).select('data', 'ticker', 'fechamento', 'emitidas', 'evento_dia', 'razao_evento_dia').sort('data', 'ticker'))
cd = pl.read_parquet(PP + '/dados/capitalizacao_documental.parquet')
print('011070, e04 2015-07 a 2015-11:'); print(cd.filter(c('company_id') == 'BR_CVM_011070', c('finalidade') == 'mensal', c('ano_mes').is_between(pl.lit('2015-07'), pl.lit('2015-11'))).select(
    'ano_mes', 'doc_ON', 'tipo_doc_ON', 'emitidas_ON', 'p_ON', 'doc_PN', 'emitidas_PN', 'p_PN', 'me_ON', 'me_PN', 'me_documental', 'mktcap_serie_v2').sort('ano_mes'))
rm = pl.read_parquet(PP + '/camada_dados/referencia/mktcap_mensal.parquet')
print('011070, referência 2015-07 a 2015-11:'); print(rm.filter(c('company_id') == 'BR_CVM_011070', c('ano_mes').is_between(pl.lit('2015-07'), pl.lit('2015-11'))).select(
    'ano_mes', 'mktcap_total', 'ticker_ON', 'fechamento_ON', 'dias_desde_ultimo_negocio_ON', 'acoes_ON', 'mktcap_ON', 'ticker_PN', 'fechamento_PN', 'dias_desde_ultimo_negocio_PN', 'acoes_PN', 'mktcap_PN', 'preco_ajustado_por_evento').sort('ano_mes'))
