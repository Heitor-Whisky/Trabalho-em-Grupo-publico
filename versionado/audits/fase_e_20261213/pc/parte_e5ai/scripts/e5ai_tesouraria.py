"""E5ai: linhas sem causa conhecida no item 1 (emitidas iguais, tesouraria diferente): eventos da companhia em volta da projeção da tesouraria,
tesouraria antes e depois e a tesouraria do documento seguinte. Uso: e5ai_tesouraria.py <pacote_r39> <pacote_e5ai> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(40); pl.Config.set_float_precision(4)
c = pl.col
PA, PB, OUT = sys.argv[1:4]
X = pl.read_csv(OUT + '/e5ai_linhas_que_mudam.csv', infer_schema_length=0).filter(c('causa') == 'sem_causa_conhecida')
K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
cols = ['tes_PN', 'tes_doc_PN', 'tes_ref_PN', 'tes_ref_original_PN', 'n_eventos_PN', 'q_PNA', 'q_PNB', 'q_PN', 'circ_PN', 'tesouraria_sem_o_cancelado_PN', 'estado_PN']
J = X.select(K).unique().join(A.select(*K, 'd', *cols), on=K).join(B.select(*K, *[c(x).alias(x + '_e5ai') for x in cols]), on=K).sort(K)
J = J.with_columns((c('tes_PN') / c('tes_PN_e5ai')).alias('tes_antes_sobre_depois'))
print(J.select(*K, 'd', 'tes_doc_PN', 'tes_ref_PN', 'tes_PN', 'tes_PN_e5ai', 'tes_antes_sobre_depois', 'q_PNA', 'q_PNA_e5ai', 'q_PNB', 'q_PNB_e5ai', 'estado_PN_e5ai'))
J.write_csv(OUT + '/e5ai_sem_causa_tesouraria.csv')
led = pl.read_parquet(PB + '/dados/eventos_ledger.parquet'); comp = pl.read_parquet(PB + '/dados/eventos_composicao.parquet')
tes = pl.read_parquet(PB + '/dados/acoes_docs_tesouraria.parquet')
print('acoes_docs_tesouraria:', dict(tes.schema))
for cid in J['company_id'].unique().sort():
    g = J.filter(c('company_id') == cid); d0, d1 = g['tes_ref_PN'].cast(pl.Date).min(), g['d'].max()
    print('\n---', cid, d0, d1)
    print(comp.filter(c('company_id') == cid, c('data_ex').is_between(d0 - pl.duration(days=400), d1 + pl.duration(days=200))).select('classe', 'data_ex', 'razao_composta', 'rotulos', 'fontes', 'evento_ids').sort('data_ex'))
    print(tes.filter(c('company_id') == cid, c('especie') == 'PN').filter(c('data_ref').is_between(d0 - pl.duration(days=200), d1 + pl.duration(days=300))).sort('data_ref').head(30))
