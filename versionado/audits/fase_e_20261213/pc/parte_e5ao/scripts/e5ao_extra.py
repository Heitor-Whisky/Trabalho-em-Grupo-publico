"""E5ao, revisão: (1) as linhas que pioram contra o me_documental, por tamanho da piora, e as de piora acima de 1% uma a uma (até 60), com o evento do razão sem igual na
camada; (2) 080152: preços e valores por ano em toda a capitalizacao_documental; p_* e preço da mais líquida de 12/2019 a 12/2020.
Uso: e5ao_extra.py <pacote_e5ao> <saida da e5ao_comparar>"""
import sys, math
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float("full")
c = pl.col
PB, S = sys.argv[1:3]
P = pl.read_csv(S + '/e5ao_serie_piora.csv', infer_schema_length=None).with_columns((c('abs_ln_nova_me') - c('abs_ln_antiga_me')).alias('piora_ln'))
cortes = [1e-6, 0.001, math.log(1.01), math.log(1.1), math.log(2)]
rot = ['<=1e-6', '1e-6..0,001', '0,001..ln1,01', 'ln1,01..ln1,1', 'ln1,1..ln2', '>ln2']
print('linhas que pioram:', P.height, '| por tamanho da piora (|ln nova/me| - |ln antiga/me|):')
print(P.with_columns(c('piora_ln').cut(cortes, labels=rot).alias('faixa'))['faixa'].value_counts().sort('faixa'))
G = P.filter(c('piora_ln') > math.log(1.01)).sort('company_id', 'ano_mes', 'finalidade')
print('piora acima de 1%:', G.height, '| companhias:', G['company_id'].n_unique(), '| mensais:', G.filter(c('finalidade') == 'mensal').height)
print(G.select('company_id', 'ano_mes', 'finalidade', 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_v2_b', 'abs_ln_antiga_me', 'abs_ln_nova_me', 'ev_especie', 'ev_data_ex', 'ev_razao').head(60))
print('por evento:'); print(G.group_by('company_id', 'ev_especie', 'ev_data_ex', 'ev_razao').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'),
                                                         c('abs_ln_nova_me').max().alias('max_abs_ln_nova_me')).sort('company_id', 'ev_data_ex'))
G.write_csv(S + '/e5ao_serie_piora_acima_1pct.csv')
B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_080152')
print('\n080152: linhas', B.height, '| por ano: me_documental não nulo, p_* não nulos, mktcap_serie_v2 não nulo')
pc = [x for x in B.columns if x.startswith('p_')]
print(B.with_columns(c('ano_mes').str.slice(0, 4).alias('ano')).group_by('ano').agg(pl.len().alias('linhas'), c('me_documental').is_not_null().sum().alias('me_doc'),
      *[c(x).is_not_null().sum().alias(x) for x in pc], c('preco_mais_liquida').is_not_null().sum().alias('preco_mais_liquida'), c('mktcap_serie_v2').is_not_null().sum().alias('serie')).sort('ano'))
X = B.filter(c('ano_mes').is_between(pl.lit('2019-12'), pl.lit('2020-12'))).sort('ano_mes', 'finalidade')
print(X.select('ano_mes', 'finalidade', *pc, 'preco_mais_liquida', 'preco_da_unica_preferencial_negociada', 'classe_sem_preco_valida', 'emitidas_ON', 'emitidas_PN', 'circ_ON', 'circ_PN',
               'doc_ON', 'tipo_doc_ON', 'doc_PN', 'tipo_doc_PN', 'me_ON', 'me_PN', 'me_documental', 'mktcap_serie_v2'))
pr = pl.read_parquet(PB + '/dados/precos_classe.parquet')
print('precos_classe da 080152 (todas as datas):', pr.filter(c('company_id') == 'BR_CVM_080152').height)
cam = pl.read_parquet(PB + '/camada_dados/dados/mktcap_mensal.parquet')
print('camada mktcap_mensal da 080152:', cam.filter(c('company_id') == 'BR_CVM_080152').height, cam.columns)
