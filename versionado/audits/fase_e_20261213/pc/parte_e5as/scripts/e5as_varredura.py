"""E5as (b): linhas do e04 cuja tesouraria vem de um documento que uma reapresentação do MESMO documento corrigiu
(acoes_docs_errata_reapresentacao, errata_tesouraria). Só leitura.
Uso: e5as_varredura.py <pacote_e5aq> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(60)
c = pl.col
P, OUT = sys.argv[1:3]
cd = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet')
er = pl.read_parquet(P + '/dados/acoes_docs_errata_reapresentacao.parquet').filter(c('errata_tesouraria'))
em = pl.read_parquet(P + '/dados/acoes_docs_emitidas.parquet')
print('colunas de documento de tesouraria:', [x for x in cd.columns if x.startswith('tes_doc') or x.startswith('pub_tes') or x == 'a'])
pub = em.select('doc_id', 'data_pub').unique('doc_id')
er = er.join(pub.rename({'doc_id': 'doc_id_reapresentado', 'data_pub': 'pub_reapresentado'}), on='doc_id_reapresentado', how='left').join(pub.rename({'data_pub': 'pub_original'}), on='doc_id', how='left')
print('### reapresentações que corrigem a tesouraria:', er.height)
print(er.select('company_id', 'tipo_doc', 'data_ref', 'especie', 'doc_id', 'pub_original', 'emitidas', 'tesouraria', 'tesouraria_versao_final', 'doc_id_reapresentado', 'pub_reapresentado'))
linhas = []
for esp in ('ON', 'PN'):
    k = er.filter(c('especie') == esp).select('company_id', c('doc_id').alias(f'tes_doc_{esp}'), c('tesouraria_versao_final').alias(f'tes_nova_{esp}'), c('doc_id_reapresentado').alias(f'reap_{esp}'), c('pub_reapresentado').alias(f'pub_reap_{esp}'))
    linhas.append(cd.join(k, on=['company_id', f'tes_doc_{esp}'], how='inner').select('company_id', 'ano_mes', 'finalidade'))
chave = pl.concat(linhas).unique()
x = cd.join(chave, on=['company_id', 'ano_mes', 'finalidade'])
for esp in ('ON', 'PN'):
    k = er.filter(c('especie') == esp).select('company_id', c('doc_id').alias(f'tes_doc_{esp}'), c('tesouraria_versao_final').alias(f'tes_nova_{esp}'), c('doc_id_reapresentado').alias(f'reap_{esp}'), c('pub_reapresentado').alias(f'pub_reap_{esp}'))
    x = x.join(k, on=['company_id', f'tes_doc_{esp}'], how='left')
def circ(esp):
    nova = pl.when(c(f'tes_nova_{esp}').is_not_null()).then(c(f'tes_nova_{esp}')).otherwise(c(f'tes_{esp}').fill_null(0))
    return pl.when(c(f'p_{esp}').is_not_null() & c(f'emitidas_{esp}').is_not_null()).then((c(f'emitidas_{esp}') - nova) * c(f'p_{esp}')).otherwise(0.0)
x = x.with_columns((circ('ON') + circ('PN')).alias('me_com_reapresentacao'))
x = x.with_columns((c('me_com_reapresentacao') / c('me_documental') - 1).alias('efeito'))
sel = ['company_id', 'ano_mes', 'finalidade', 'a', 'tes_doc_ON', 'tes_ON', 'tes_nova_ON', 'reap_ON', 'pub_reap_ON', 'tes_doc_PN', 'tes_PN', 'tes_nova_PN', 'reap_PN', 'pub_reap_PN',
       'tesouraria_indeterminada_ON', 'tesouraria_indeterminada_PN', 'tesouraria_do_itr_da_mesma_data_ON', 'tesouraria_do_itr_da_mesma_data_PN', 'p_ON', 'p_PN', 'me_documental', 'mktcap_serie_v2', 'me_com_reapresentacao', 'efeito']
x = x.select([s for s in sel if s in x.columns]).sort('company_id', 'ano_mes', 'finalidade')
print('\n### linhas do e04 com tesouraria de documento reapresentado:', x.height)
print(x)
print('\n### NA com tesouraria indeterminada:')
print(x.filter(c('me_documental').is_null()))
x.write_csv(OUT + '/e5as_reapresentacoes_tesouraria.csv')
