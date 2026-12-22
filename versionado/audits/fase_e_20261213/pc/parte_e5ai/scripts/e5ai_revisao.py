"""E5ai, revisão: (a) 011398, passos da base normalizada por documento; (b) toda chave com qualquer coluna comum diferente; (c) data e prova das linhas dos descartes;
(d) camada da 021490 em 04/2016; (e) acoes_docs_tesouraria entre as rodadas; (f) 014320 e eventos das 18 linhas de tesouraria; (g) fatores do e02 (antes em python -c);
(h) documentos de tesouraria entre as datas ex dos pares; (i) base_do_documento da 021490. Uso: e5ai_revisao.py <pacote_r39> <pacote_e5ai> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(60)
c = pl.col
PA, PB, OUT = sys.argv[1:4]
ler = lambda p, t: pl.read_parquet(f'{p}/dados/{t}.parquet')
CIAS9 = ['BR_CVM_011398', 'BR_CVM_011592', 'BR_CVM_012653', 'BR_CVM_012696', 'BR_CVM_013986', 'BR_CVM_014320', 'BR_CVM_016101', 'BR_CVM_021490', 'BR_CVM_021636']
print('### (a) 011398')
for n, p in (('r39', PA), ('e5ai', PB)):
    print(n, 'eventos_composicao'); print(ler(p, 'eventos_composicao').filter(c('company_id') == 'BR_CVM_011398').select('classe', 'data_ex', 'razao_composta', 'rotulos', 'fontes').sort('data_ex', 'classe'))
KD = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
ea, eb = ler(PA, 'acoes_docs_emitidas'), ler(PB, 'acoes_docs_emitidas')
x = ea.filter(c('company_id') == 'BR_CVM_011398', c('especie') == 'PN').select(*KD, 'emitidas', c('q_normalizada').alias('qn_r39')).join(
    eb.filter(c('company_id') == 'BR_CVM_011398', c('especie') == 'PN').select(*KD, c('q_normalizada').alias('qn_e5ai')), on=KD) \
    .with_columns((c('qn_r39') / c('emitidas')).log().round(6).alias('ln_qn_sobre_emit_r39'), (c('qn_e5ai') / c('emitidas')).log().round(6).alias('ln_qn_sobre_emit_e5ai'),
                  (c('qn_r39') / c('qn_e5ai')).round(6).alias('razao')).sort('data_ref')
print(x.select('tipo_doc', 'doc_id', 'data_ref', 'emitidas', 'ln_qn_sobre_emit_r39', 'ln_qn_sobre_emit_e5ai', 'razao'))
x.write_csv(OUT + '/R_a_011398_base_normalizada.csv')
print('\n### (b) qualquer coluna comum diferente')
K = ['company_id', 'ano_mes', 'finalidade']
A, B = ler(PA, 'capitalizacao_documental'), ler(PB, 'capitalizacao_documental')
COM = [x_ for x_ in A.columns if x_ in B.columns and x_ not in K]
J = A.join(B, on=K, how='full', suffix='_b', coalesce=True)
def dif(col):
    u, v = c(col), c(col + '_b')
    if A.schema[col].is_float():
        return ~(u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False))
    return ~u.eq_missing(v)
J = J.with_columns(pl.concat_str([pl.when(dif(x_)).then(pl.lit(x_)) for x_ in COM], separator=',', ignore_nulls=True).alias('colunas'))
Q = J.filter(c('colunas') != '').select(*K, 'colunas')
print('chaves com qualquer coluna diferente:', Q.height, '| companhias:', sorted(Q['company_id'].unique().to_list()))
print('fora das 9 companhias conhecidas:', Q.filter(~c('company_id').is_in(CIAS9)).height)
print(Q.group_by('company_id').agg(pl.len(), c('colunas').str.split(',').explode().unique().sort().str.join(' ')).sort('company_id'))
Q.write_csv(OUT + '/R_b_chaves_qualquer_coluna.csv')
for col in ('movimento_sem_documento_razao', 'base_documento_PN', 'leitura_descartada_data_prova', 'leitura_descartada_prova_posterior', 'n_eventos_PN'):
    s = J.filter(dif(col)).select(*K, c(col).alias('antes'), c(col + '_b').alias('depois'))
    print(col, s.height); print(s.sort(K).head(40))
print('\n### (c) linhas dos descartes: disponibilidade e prova')
sel = J.filter(((c('company_id') == 'BR_CVM_021636') & c('ano_mes').is_in(['2020-12', '2021-03', '2021-04'])) | ((c('company_id') == 'BR_CVM_016101') & (c('ano_mes') == '2025-05'))) \
    .select(*K, 'd', 'a', 'a_b', 'leitura_descartada_data_prova', 'leitura_descartada_data_prova_b', 'leitura_descartada_prova_posterior', 'leitura_descartada_prova_posterior_b',
            'evidencia_exclusao_ON_b', 'anchor_afetada_por_exclusao_ON_b', c('doc_ON').cast(pl.Utf8), c('doc_ON_b').cast(pl.Utf8), 'pub_ON_b', 'utilizavel_desde_ON_b').sort(K)
print(sel); sel.write_csv(OUT + '/R_c_descartes_prova.csv')
print('\n### (d) camada, 021490 PN em 2016')
CAM = PA + '/camada_dados/dados'
print(pl.read_parquet(CAM + '/eventos.parquet').filter(c('company_id') == 'BR_CVM_021490', c('data_ex').dt.year() == 2016).select('classe', 'label', 'razao', 'data_aprovacao', 'data_ex', 'fonte', 'status'))
ad = pl.read_parquet(CAM + '/acoes_diarias.parquet').filter(c('company_id') == 'BR_CVM_021490', c('data').is_between(pl.date(2016, 1, 1), pl.date(2016, 9, 30))).sort('especie', 'data')
ad = ad.filter((c('emitidas') != c('emitidas').shift(1).over('especie')).fill_null(True) | (c('emitidas') != c('emitidas').shift(-1).over('especie')).fill_null(True))
print(ad); ad.write_csv(OUT + '/R_d_camada_021490_2016.csv')
print(pl.read_parquet(CAM + '/conferencia_ancoras.parquet').filter(c('company_id') == 'BR_CVM_021490', c('data').is_between(pl.date(2016, 1, 1), pl.date(2016, 9, 30))).sort('especie', 'data'))
print('\n### (e) acoes_docs_tesouraria entre as rodadas')
ta, tb = ler(PA, 'acoes_docs_tesouraria'), ler(PB, 'acoes_docs_tesouraria')
print('linhas', ta.height, tb.height, '| colunas iguais:', ta.columns == tb.columns)
KT = [x_ for x_ in ta.columns if x_ in ('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub')]
ta = ta.with_columns(pl.all().cast(pl.Utf8)); tb = tb.with_columns(pl.all().cast(pl.Utf8))
so_a = ta.join(tb, on=ta.columns, how='anti', nulls_equal=True); so_b = tb.join(ta, on=tb.columns, how='anti', nulls_equal=True)
print('linhas só na r39:', so_a.height, '| só na e5ai:', so_b.height)
print(so_a.select(*KT, 'tesouraria', 'base_tesouraria', 'data_ref_efetiva').sort(KT).head(40)); print(so_b.select(*KT, 'tesouraria', 'base_tesouraria', 'data_ref_efetiva').sort(KT).head(40))
pl.concat([so_a.with_columns(pl.lit('r39').alias('rodada')), so_b.with_columns(pl.lit('e5ai').alias('rodada'))]).write_csv(OUT + '/R_e_tesouraria_docs_diferentes.csv')
print('\n### (f) 18 linhas de tesouraria')
st = pl.read_csv(OUT + '/e5ai_sem_causa_tesouraria.csv', infer_schema_length=0)
print(st.select('company_id', 'ano_mes', 'tes_doc_PN', 'tes_ref_PN', 'tes_PN', 'tes_PN_e5ai', 'tes_antes_sobre_depois', 'n_eventos_PN', 'n_eventos_PN_e5ai'))
comp = ler(PB, 'eventos_composicao')
print(comp.filter(c('company_id') == 'BR_CVM_014320', c('data_ex').is_between(pl.date(2010, 1, 1), pl.date(2011, 6, 30))).select('classe', 'data_ex', 'razao_composta', 'rotulos', 'fontes').sort('data_ex'))
print('\n### (g) fatores do e02 (q_normalizada r39/e5ai), ln_base_pos e descartes que viram')
d = pl.read_csv(OUT + '/A_documentos_e02_que_mudam.csv', infer_schema_length=0)
print(d.filter(c('company_id').is_in(['BR_CVM_011398', 'BR_CVM_011592', 'BR_CVM_021490'])).with_columns((c('q_normalizada').cast(pl.Float64) / c('q_normalizada_e5ai').cast(pl.Float64)).round(6).alias('r'))
      .group_by('company_id', 'especie', 'r').len().sort('company_id', 'r'))
print(d.filter(c('colunas_que_mudam').str.contains('base_do_documento|ln_base_pos|data_ref_efetiva')).select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'base_do_documento', 'base_do_documento_e5ai',
      'data_ref_efetiva', 'data_ref_efetiva_e5ai', 'ln_base_pos', 'ln_base_pos_e5ai'))
print(d.filter(c('descartado_por_inconsistencia') != c('descartado_por_inconsistencia_e5ai')).select('company_id', 'especie', 'doc_id', 'data_ref', 'descartado_por_inconsistencia', 'descartado_por_inconsistencia_e5ai'))
print('\n### (h) documentos de tesouraria entre as datas ex dos pares')
SA = pl.read_csv(OUT + '/A_registros_fora_do_acumulado.csv', try_parse_dates=True)
tbd = ler(PB, 'acoes_docs_tesouraria')
for r in SA.iter_rows(named=True):
    s = tbd.filter(c('company_id') == r['company_id'], c('data_ref').is_between(r['data_ex_fica'], r['data_ex_sai']))
    print(r['company_id'], r['data_ex_fica'], r['data_ex_sai'], 'documentos de tesouraria:', s.height); print(s.select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'tesouraria')) if s.height else None
