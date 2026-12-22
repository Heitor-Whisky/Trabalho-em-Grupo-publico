"""E5ag, segunda leitura: o que a primeira deixou em aberto (A pela lista da _r27f, B 021180 ON, 022365, 004537 PN, varredura do 17.2 nos casos conhecidos, E 130908, F fluxos de 016101).
Uso: e5ag_ler2.py <pacote> <saida> <linhas_r27f_vs_r27a.csv>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(150); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
c = pl.col
PB, OUT, R27 = sys.argv[1:4]
r = lambda n: pl.read_parquet(f'{PB}/dados/{n}.parquet')
EM, FL, TE = r('acoes_docs_emitidas'), r('acoes_docs_fluxos'), r('acoes_docs_tesouraria')
EM = EM.with_columns(c('doc_id').cast(pl.Utf8))
X = pl.read_parquet(OUT + '/e5ag_linhas.parquet')
CD = r('capitalizacao_documental')
# A: as linhas "piora" da _r27f para as 7 companhias, como estão na e5af
CA = ['BR_CVM_020060', 'BR_CVM_013854', 'BR_CVM_021636', 'BR_CVM_020028', 'BR_CVM_011320', 'BR_CVM_025399', 'BR_CVM_013765']
l27 = pl.read_csv(R27, infer_schema_length=0).filter(c('company_id').is_in(CA) & (c('julgamento') != 'melhora'))
l27 = l27.filter((c('company_id') != 'BR_CVM_013765') | c('ano_mes').is_between(pl.lit('2010-08'), pl.lit('2010-10')))
me = CD.select('company_id', 'ano_mes', 'finalidade', *[x for x in ('me_documental', 'doc_ON', 'doc_PN', 'emitidas_ON', 'emitidas_PN') if x in CD.columns])
A = l27.join(me, on=['company_id', 'ano_mes', 'finalidade'], how='left').with_columns(
    razao_e5af_camada=c('me_documental') / c('mktcap_serie_v2').cast(pl.Float64))
A.write_csv(OUT + '/A_lista_r27f_na_e5af.csv')
print('### A: linhas não "melhora" da _r27f nas 7 companhias:', A.height)
print(A.select('company_id', 'ano_mes', 'finalidade', 'mktcap_serie_v2', 'me_r27f', 'me_documental', 'razao_e5af_camada', 'doc_r27f', 'doc_ON', 'doc_PN', 'emitidas_ON', 'emitidas_PN', 'julgamento'))
# vizinhos de cada linha da lista (da primeira leitura)
Xa = X.join(A.select('company_id', 'ano_mes', 'finalidade').unique(), on=['company_id', 'ano_mes', 'finalidade'])
print(Xa.filter(c('emitidas') > 0).select('company_id', 'especie', 'finalidade', 'ano_mes', 'a', 'doc', 'tipo_doc', 'emitidas', 'v_doc_itr_ant', 'v_em_d_itr_ant', 'v_doc_itr_seg', 'v_em_d_itr_seg', 'v_doc_fre_ant', 'v_em_d_fre_ant', 'v_doc_fre_seg', 'v_em_d_fre_seg'))
Xa.write_csv(OUT + '/A_lista_r27f_vizinhos.csv')
# documentos usados por essas linhas e a série de emitidas das 7 companhias perto delas
for co in CA:
    am = A.filter(c('company_id') == co)
    if am.height == 0:
        continue
    lo, hi = am['ano_mes'].min(), am['ano_mes'].max()
    y0, y1 = int(lo[:4]) - 1, int(hi[:4]) + 1
    s = EM.filter((c('company_id') == co) & (c('data_ref').dt.year().is_between(y0, y1)) & (c('emitidas') > 0)).sort('data_ref_efetiva', 'data_pub').select(
        'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'emitidas', 'base_do_documento', 'descartado_por_inconsistencia', 'estado_emitidas')
    print(f'--- série de {co} ({y0}-{y1})'); print(s)
# B
print('### B: 021180 linhas 2010-08 a 11 (todas as colunas de quantidade)')
print(CD.filter((c('company_id') == 'BR_CVM_021180') & c('ano_mes').is_between(pl.lit('2010-08'), pl.lit('2011-01'))).select(
    'ano_mes', 'finalidade', 'doc_ON', 'emitidas_ON', 'q_ON', 'tes_ON', 'me_ON', 'estado_ON', 'doc_PN', 'emitidas_PN', 'estado_PN'))
print(EM.filter((c('company_id') == 'BR_CVM_021180') & c('data_ref').dt.year().is_between(2009, 2011)).sort('data_ref_efetiva').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia', 'estado_emitidas'))
print('### B: 022365 emitidas 2011-2013')
s = EM.filter((c('company_id') == 'BR_CVM_022365') & c('data_ref').dt.year().is_between(2010, 2013)).sort('data_ref_efetiva').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia', 'estado_emitidas')
print(s)
print(CD.filter((c('company_id') == 'BR_CVM_022365') & c('ano_mes').is_between(pl.lit('2011-01'), pl.lit('2013-06'))).select('ano_mes', 'finalidade', 'doc_ON', 'emitidas_ON', 'tes_ON', 'me_ON', 'estado_ON', 'doc_PN', 'emitidas_PN', 'me_PN'))
print('### B: 004537 2020-06')
print(CD.filter((c('company_id') == 'BR_CVM_004537') & c('ano_mes').is_between(pl.lit('2020-04'), pl.lit('2020-08'))).select('ano_mes', 'finalidade', 'tes_doc_ON', 'tes_ON', 'circ_ON', 'me_ON', 'estado_ON', 'tes_doc_PN', 'tes_PN', 'circ_PN', 'me_PN', 'estado_PN'))
print(TE.filter((c('company_id') == 'BR_CVM_004537') & c('doc_id').cast(pl.Utf8).is_in(['94518', '94671'])).select('especie', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_tesouraria'))
print('### B: varredura nos casos conhecidos')
v = pl.read_csv(OUT + '/B_varredura_total_igual_ao_ultimo_aumento.csv', infer_schema_length=0)
print(v.select('company_id', 'especie', 'doc_id', 'data_ref', 'emitidas', 'dfl', 'delta', 'doc_ant', 'em_ant', 'doc_seg', 'em_seg', 'ant_seg_concordam', 'linhas'))
fl = FL.with_columns(c('doc_id').cast(pl.Utf8)).filter(c('company_id').is_in(['BR_CVM_021180', 'BR_CVM_022365', 'BR_CVM_020028']) & (c('data').dt.year() <= 2012))
print(fl.select('company_id', 'especie', 'data', 'delta', 'tipo_fluxo', 'doc_id', 'publicado_em', 'emitidas').sort('company_id', 'data'))
print('### E: 021180 docs de 2023-08 e 09')
print(EM.filter((c('company_id') == 'BR_CVM_021180') & c('doc_id').is_in(['130526', '130908', '131109', '124791', '131450'])).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'pub_primeira', 'emitidas'))
print('### F: fluxos de 016101, 2024-2026')
print(FL.filter((c('company_id') == 'BR_CVM_016101') & (c('data').dt.year() >= 2024)).select('especie', 'data', 'delta', 'tipo_fluxo', 'doc_id', 'publicado_em', 'emitidas', 'ipe_divulgacao_data', 'ipe_divulgacao_assunto').sort('data'))
