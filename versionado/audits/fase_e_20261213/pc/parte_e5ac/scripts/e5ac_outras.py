"""E5ac (revisão): outras tabelas que o e04 grava, lista completa das colunas que mudam, estados do pacote contra NA, e a 020613 na E5ab.
Uso: e5ac_outras.py <r34> <e5ac2> <e5ab_saidas> <saida>"""
import sys, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250)
c = pl.col
R34, AC2, E5AB, OUT = sys.argv[1:5]
TAB = ['capa_liquida_de_tesouraria', 'documentos_sem_registro_da_incorporacao', 'especies_trocadas_no_documento', 'fluxos_base_posterior_ao_evento',
       'reconciliacao_quantidades', 'reorganizacoes_fluxos_incorporacao', 'reorganizacoes_tipos', 'trocas_por_ativos_listados_decisao']
res = []
for t in TAB:
    a = pl.read_parquet(f'{R34}/dados/{t}.parquet'); b = pl.read_parquet(f'{AC2}/dados/{t}.parquet')
    ig = a.columns == b.columns and a.shape == b.shape and a.equals(b, null_equal=True)
    if not ig and a.columns == b.columns:
        sa = a.sort(a.columns, nulls_last=True); sb = b.sort(b.columns, nulls_last=True)
        ig_ord = sa.equals(sb, null_equal=True)
    else:
        ig_ord = ig
    res.append((t, str(a.shape), str(b.shape), ig, ig_ord))
    print(f'{t}: r34 {a.shape} e5ac2 {b.shape} | igual: {ig} | igual sem ordem: {ig_ord}')
pl.DataFrame(res, schema=['tabela', 'forma_r34', 'forma_e5ac2', 'igual', 'igual_sem_ordem'], orient='row').write_csv(OUT + '/outras_tabelas_do_e04.csv')

K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(f'{R34}/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(f'{AC2}/dados/capitalizacao_documental.parquet')
COM = [x for x in A.columns if x in B.columns and x not in K]
J = A.join(B, on=K, how='inner', suffix='_b')
cont = []
for col in COM:
    u, v = c(col), c(col + '_b')
    if A.schema[col].is_float():
        d_ = ~((u.is_null() & v.is_null()) | ((u - v).abs() <= 1e-12 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False))
    else:
        d_ = ~u.eq_missing(v)
    n = J.select(d_.sum()).item()
    if n:
        cont.append((col, n))
C = pl.DataFrame(cont, schema=['coluna', 'linhas_diferentes'], orient='row').sort('linhas_diferentes', descending=True)
C.write_csv(OUT + '/a_colunas_que_mudam.csv')
print('\ncolunas que mudam (todas):'); print(C)
print('emitidas_* ou doc_* (âncora) mudam:', [x for x, _ in cont if x.startswith(('emitidas_', 'doc_', 'ref_', 'versao_', 'tipo_doc_'))])

print('\nestados do pacote contra NA (antes e depois)')
for e in ('ON', 'PN'):
    for nome, x in (('r34', A), ('e5ac2', B)):
        t_ = x.group_by(c(f'estado_{e}').alias('estado'), c(f'tesouraria_indeterminada_{e}').alias('indet'), c(f'circ_{e}').is_null().alias('circ_NA')).len().sort('len', descending=True)
        print(e, nome, t_.rows()[:12])
for nome, x in (('r34', A), ('e5ac2', B)):
    print(nome, 'me_documental NA por causa:', x.group_by(c('causa_sem_valor'), c('me_documental').is_null().alias('me_NA')).len().sort('len', descending=True).rows()[:12])
mk = (c('tesouraria_da_serie_das_emitidas_ON').fill_null(False) | c('tesouraria_da_serie_das_emitidas_PN').fill_null(False))
Bm = B.filter(mk).select(*K).join(A, on=K)
print('marcadas: estado e causa na r34 e na e5ac2 iguais?',
      Bm.select(*K, 'estado_ON', 'estado_PN', 'causa_sem_valor', 'tesouraria_indeterminada_ON', 'tesouraria_indeterminada_PN').equals(
      B.filter(mk).select(*K, 'estado_ON', 'estado_PN', 'causa_sem_valor', 'tesouraria_indeterminada_ON', 'tesouraria_indeterminada_PN').join(Bm.select(*K), on=K).sort(K).select(*K, 'estado_ON', 'estado_PN', 'causa_sem_valor', 'tesouraria_indeterminada_ON', 'tesouraria_indeterminada_PN')
      if False else B.filter(mk).sort(K).select(*K, 'estado_ON', 'estado_PN', 'causa_sem_valor', 'tesouraria_indeterminada_ON', 'tesouraria_indeterminada_PN'), null_equal=True) if Bm.height else None)
print(B.filter(mk).group_by('estado_ON', 'estado_PN', 'causa_sem_valor').len().rows())
for e in ('ON', 'PN'):
    inc = [(n, x.filter(c(f'estado_{e}').is_in(['ausente']) & c(f'circ_{e}').is_not_null()).height, x.filter(c(f'tesouraria_indeterminada_{e}').fill_null(False) & c(f'circ_{e}').is_not_null()).height,
            x.filter(c('causa_sem_valor').is_not_null() & c('me_documental').is_not_null()).height, x.filter(c('causa_sem_valor').is_null() & c('me_documental').is_null()).height) for n, x in (('r34', A), ('e5ac2', B))]
    print(e, '(rodada, estado ausente com circ, tesouraria indeterminada com circ, causa_sem_valor com me, me NA sem causa):', inc)

print('\n020613 na E5ab')
p1 = pl.read_csv(E5AB + '/p1_delta_acima_1pct.csv', infer_schema_length=0)
print(p1.filter((c('company_id') == 'BR_CVM_020613') & (c('ano_mes') == '2014-12')).select('finalidade', 'especie', 'emitidas_linha', 'doc_tes', 'emitidas_doc_tes', 'tes_doc_cru', 'emitidas_doc_emit_cru', 'fator', 'origem_fator', 'emitidas_doc_tes_levada', 'delta', 'delta_pct'))
print('linhas×espécie com Delta infinito no passo 1 da E5ab:', p1.filter(c('delta_pct').is_in(['inf', '-inf'])).height, '| companhias:', p1.filter(c('delta_pct').is_in(['inf', '-inf']))['company_id'].n_unique())
print('FIM')
