"""E5at, leitura à parte: 022799 01 a 03/2014 no pacote dado (documentos, preço e data do preço, tesouraria) e os preços diários em volta. Uso: <pacote>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float("full")
c = pl.col; P = sys.argv[1]
d = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_022799', c('finalidade') == 'mensal', c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2014-01'), pl.lit('2014-03'))).sort('ano_mes')
for r in d.iter_rows(named=True):
    print({k: r[k] for k in ('ano_mes', 'd', 'a', 'emitidas_ON', 'doc_ON', 'versao_ON', 'pub_ON', 'tes_ON', 'tes_doc_ON', 'q_ON', 'p_ON', 'me_ON', 'p_PN', 'q_PN', 'preco_mais_liquida', 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_sem_curados', 'classe_sem_preco_valida', 'causa_sem_valor')})
px = pl.read_parquet(P + '/dados/precos_classe.parquet').filter(c('company_id') == 'BR_CVM_022799', c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2014-01'), pl.lit('2014-03')))
print(px.sort('ano_mes'))
bd = pl.read_parquet(P + '/camada_dados/dados/base_diaria.parquet').filter(c('company_id') == 'BR_CVM_022799', c('data').cast(pl.Utf8).is_between(pl.lit('2014-02-17'), pl.lit('2014-03-07')))
print(bd.columns); print(bd.sort('data', 'ticker'))
mm = pl.read_parquet(P + '/camada_dados/dados/mktcap_mensal.parquet').filter(c('company_id') == 'BR_CVM_022799')
print(mm.columns); print(mm.filter(pl.any_horizontal(c(x).cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2014-01'), pl.lit('2014-03')) for x in mm.columns if x in ('ano_mes', 'data', 'mes'))))
print('\n### compacto')
print(bd.select('data', 'ticker', 'bdi_code', 'fechamento', 'negocios', 'quantidade').sort('data', 'ticker'))
print(mm.filter(c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2014-01'), pl.lit('2014-03'))).select('ano_mes', 'mktcap_total', 'preco_mais_liquida', 'ticker_mais_liquido', 'marcas', 'ticker_ON', 'fechamento_ON', *[x for x in mm.columns if 'ON' in x and x not in ('ticker_ON', 'fechamento_ON')][:6]))
