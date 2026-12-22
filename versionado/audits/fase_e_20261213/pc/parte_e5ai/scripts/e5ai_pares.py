"""E5ai, itens A a D do complemento (PR 138, head 3a74dfb5).
A: registros de PN que saem do acumulado da espécie (atos_da_especie do próprio head sobre eventos_composicao), com os documentos do e02 que mudam
   (escala, base, descarte) e as linhas do e04 que mudam, por companhia. B: documentos com data de referência entre as duas datas ex de cada par.
C: eventos só de UNT, sem par em ON ou PN, dentro do intervalo de projeção da PN de uma linha (o motor os aplica à espécie inteira).
D: camada v2_06 (eventos_especie só junta PNA e PNB de razão idêntica no mesmo dia): pares que entram duas vezes e a quantidade diária em volta.
Uso: e5ai_pares.py <pacote_r39> <pacote_e5ai> <repo_e5ai> <saida>"""
import sys, os
from datetime import timedelta
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(150); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(50)
c = pl.col
PA, PB, REPO, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, REPO + '/marketdata/ff3/etapas')
from motor_quantidades import atos_da_especie, DIAS_MESMO_ATO, FOLGA_MESMO_ATO
ler = lambda p, t: pl.read_parquet(f'{p}/dados/{t}.parquet')
# ---------- A
comp = ler(PB, 'eventos_composicao')
pn = comp.filter(c('classe') != 'ON', c('razao_composta') > 0)
saem, pares = [], []
for (cid,), g in pn.group_by(['company_id']):
    l = list(g.select('data_ex', 'classe', 'razao_composta').iter_rows())
    fica = atos_da_especie(l)
    for x in sorted(set(l) - set(fica)):
        par = [y for y in fica if y[1] != x[1] and 0 < (x[0] - y[0]).days <= DIAS_MESMO_ATO and y[2] and abs(x[2] / y[2] - 1) <= FOLGA_MESMO_ATO]
        y = par[0] if par else (None, None, None)
        saem.append({'company_id': cid, 'classe_sai': x[1], 'data_ex_sai': x[0], 'razao_sai': x[2], 'classe_fica': y[1], 'data_ex_fica': y[0], 'razao_fica': y[2]})
SA = pl.DataFrame(saem, schema={'company_id': pl.String, 'classe_sai': pl.String, 'data_ex_sai': pl.Date, 'razao_sai': pl.Float64, 'classe_fica': pl.String, 'data_ex_fica': pl.Date, 'razao_fica': pl.Float64}).sort('company_id', 'data_ex_sai')
led = ler(PB, 'eventos_ledger')
SA = SA.join(comp.select('company_id', c('classe').alias('classe_sai'), c('data_ex').alias('data_ex_sai'), c('rotulos').alias('rotulo_sai'), c('evento_ids').alias('ids_sai'), c('fontes').alias('fontes_sai')),
             on=['company_id', 'classe_sai', 'data_ex_sai'], how='left')
SA.write_csv(OUT + '/A_registros_fora_do_acumulado.csv'); print('### A. registros que saem do acumulado da espécie:', SA.height); print(SA)
CIAS = SA['company_id'].unique().to_list()
KD = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
CMP = ['emitidas', 'q_normalizada', 'escala_corrigida_x1000', 'ln_base_pre', 'ln_base_pos', 'fator_para_base_anterior', 'base_do_documento', 'data_ref_efetiva',
       'descartado_por_inconsistencia', 'evidencia_exclusao', 'ln_razao_anterior', 'ln_razao_proximo', 'estado_emitidas']
ea, eb = ler(PA, 'acoes_docs_emitidas'), ler(PB, 'acoes_docs_emitidas')
print('acoes_docs_emitidas r39', ea.height, 'e5ai', eb.height, '| chaves únicas', ea.select(KD).n_unique(), eb.select(KD).n_unique())
ea = ea.group_by(KD).agg([c(x).first() for x in CMP]); eb = eb.group_by(KD).agg([c(x).first() for x in CMP])
JD = ea.join(eb, on=KD, how='full', suffix='_e5ai', coalesce=True)
def dif(x):
    u, v = c(x), c(x + '_e5ai')
    if ea.schema[x].is_float():
        return ~(u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False))
    return ~u.eq_missing(v)
JD = JD.with_columns(pl.concat_str([pl.when(dif(x)).then(pl.lit(x)) for x in CMP], separator=',', ignore_nulls=True).alias('colunas_que_mudam'))
DD = JD.filter(c('colunas_que_mudam') != '')
print('\ndocumentos (e02) que mudam, todas as companhias:', DD.height); print(DD.group_by('company_id').agg(pl.len().alias('docs'), c('colunas_que_mudam').unique().str.join(' | ')).sort('company_id'))
DD.select(*KD, 'colunas_que_mudam', *[y for x in CMP for y in (x, x + '_e5ai')]).sort(KD).write_csv(OUT + '/A_documentos_e02_que_mudam.csv')
print(DD.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'colunas_que_mudam', 'emitidas', 'emitidas_e5ai', 'q_normalizada', 'q_normalizada_e5ai', 'ln_base_pos', 'ln_base_pos_e5ai',
                'descartado_por_inconsistencia', 'descartado_por_inconsistencia_e5ai').sort('company_id', 'especie', 'data_ref', 'doc_id').head(80))
# ---------- B
docs = ler(PB, 'acoes_docs_emitidas').select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia').unique()
bl = []
for r in SA.iter_rows(named=True):
    if r['data_ex_fica'] is None: continue
    s = docs.filter(c('company_id') == r['company_id'], c('data_ref').is_between(r['data_ex_fica'], r['data_ex_sai']))
    bl.append(s.with_columns(pl.lit(r['data_ex_fica']).alias('data_ex_fica'), pl.lit(r['data_ex_sai']).alias('data_ex_sai'), pl.lit(r['classe_sai']).alias('classe_sai')))
B = pl.concat(bl) if bl else pl.DataFrame()
print('\n### B. documentos com data de referência entre as duas datas ex (inclusive):', B.height); print(B)
if B.height: B.write_csv(OUT + '/B_documentos_entre_datas_ex.csv')
# ---------- C
unt = comp.filter(c('classe') == 'UNT', c('razao_composta') > 0)
outros = comp.filter(c('classe') != 'UNT', c('razao_composta') > 0).select('company_id', c('data_ex').alias('dx2'), c('classe').alias('cl2'), c('razao_composta').alias('rz2'))
u = unt.join(outros, on='company_id', how='left').with_columns(
    (((c('dx2') - c('data_ex')).dt.total_days().abs() <= DIAS_MESMO_ATO) & ((c('razao_composta') / c('rz2') - 1).abs() <= FOLGA_MESMO_ATO)).fill_null(False).alias('par'))
so_unt = u.group_by('company_id', 'data_ex', 'razao_composta', 'rotulos', 'evento_ids', 'fontes').agg(c('par').any().alias('tem_par'),
         pl.concat_str([c('cl2'), c('dx2').cast(pl.Utf8)], separator=' ').filter(c('par')).alias('pares')).sort('company_id', 'data_ex')
print('\n### C. eventos de UNT:', so_unt.height, '| sem par em ON ou PN:', so_unt.filter(~c('tem_par')).height); print(so_unt)
so_unt.with_columns(c('pares').list.join('; ')).write_csv(OUT + '/C_eventos_unt.csv')
cd = ler(PB, 'capitalizacao_documental').select('company_id', 'ano_mes', 'finalidade', 'd', c('ref_efetiva_PN').cast(pl.Date), c('doc_PN').cast(pl.Utf8), 'emitidas_PN', 'n_eventos_PN', 'estado_PN')
cl = cd.join(so_unt.filter(~c('tem_par')).select('company_id', c('data_ex').alias('dx_unt'), c('razao_composta').alias('razao_unt')), on='company_id').filter(
    c('emitidas_PN').is_not_null(), c('n_eventos_PN') > 0,
    ((c('ref_efetiva_PN') < c('dx_unt')) & (c('dx_unt') <= c('d'))) | ((c('d') < c('dx_unt')) & (c('dx_unt') <= c('ref_efetiva_PN'))))
print('linhas (e5ai) com evento só de UNT no intervalo de projeção da PN:', cl.height); print(cl.sort('company_id', 'finalidade', 'ano_mes').head(80))
cl.write_csv(OUT + '/C_linhas_com_evento_so_unt.csv')
# ---------- D
CAM = PA + '/camada_dados/dados'
ev = pl.read_parquet(CAM + '/eventos.parquet').filter(c('status').is_in(['ok', 'ex_por_salto_de_preco']), c('classe') != 'UNT', c('classe').is_not_null()) \
    .with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'))
evs = ev.select('company_id', 'especie', 'classe', 'data_ex', 'razao', 'label', 'fonte').sort(pl.all()).unique(['company_id', 'especie', 'data_ex', 'razao'], keep='first', maintain_order=True)
e2 = evs.filter(c('especie') == 'PN')
pp = e2.join(e2, on='company_id', suffix='_2').filter(c('classe') < c('classe_2'), (c('data_ex_2') - c('data_ex')).dt.total_days().abs() <= DIAS_MESMO_ATO,
                                                     ((c('razao') / c('razao_2')) - 1).abs() <= FOLGA_MESMO_ATO) \
    .select('company_id', 'classe', 'data_ex', 'razao', 'label', 'fonte', 'classe_2', 'data_ex_2', 'razao_2', 'label_2', 'fonte_2') \
    .with_columns(((c('data_ex_2') - c('data_ex')).dt.total_days()).alias('dias'), (c('razao') == c('razao_2')).alias('razao_identica')).sort('company_id', 'data_ex')
print('\n### D. camada: pares de classes de PN que entram duas vezes no acumulado da espécie (razão a 1%, até 10 dias; o mesmo dia com razão idêntica já é juntado):', pp.height, '| companhias', pp['company_id'].n_unique())
print(pp); pp.write_csv(OUT + '/D_camada_pares_duas_vezes.csv')
ad = pl.read_parquet(CAM + '/acoes_diarias.parquet').filter(c('especie') == 'PN')
ca = pl.read_parquet(CAM + '/conferencia_ancoras.parquet').filter(c('especie') == 'PN')
mm = pl.read_parquet(CAM + '/mktcap_mensal.parquet')
cdb = ler(PB, 'capitalizacao_documental'); cda = ler(PA, 'capitalizacao_documental')
dl = []
for cid, ini, fim in (('BR_CVM_011592', '2018-12-21', '2018-12-21'), ('BR_CVM_011592', '2022-04-22', '2022-04-25'), ('BR_CVM_011398', '2015-01-19', '2015-01-20')):
    i0, i1 = pl.Series([ini]).str.to_date()[0], pl.Series([fim]).str.to_date()[0]
    w0, w1 = i0 - timedelta(days=120), i1 + timedelta(days=200)
    print(f'\n--- {cid} {ini}..{fim}')
    print('eventos da camada (todas as classes):'); print(pl.read_parquet(CAM + '/eventos.parquet').filter(c('company_id') == cid, c('data_ex').is_between(w0, w1)).select('classe', 'isin', 'label', 'razao', 'data_aprovacao', 'data_ex', 'fonte', 'status'))
    s = ad.filter(c('company_id') == cid, c('data').is_between(w0, w1)).sort('data')
    s = s.filter((c('emitidas') != c('emitidas').shift(1)).fill_null(True) | (c('emitidas') != c('emitidas').shift(-1)).fill_null(True))
    print('quantidade diária da PN (camada), só os dias de mudança:'); print(s.select('data', 'emitidas', 'tesouraria', 'circulacao', 'marca_tesouraria'))
    dl.append(s.with_columns(pl.lit(cid).alias('cia'), pl.lit(ini).alias('par')))
    print('âncoras da camada (PN):'); print(ca.filter(c('company_id') == cid, c('data').is_between(w0, w1)).select('data', 'fonte', 'ancora', 'projetada', 'dif_log', 'tratamento').sort('data'))
    print('mktcap_mensal (camada):'); print(mm.filter(c('company_id') == cid, c('data_mes').is_between(w0, w1)).select('ano_mes', 'acoes_PN', 'acoes_PNA', 'acoes_PNB', 'mktcap_total').sort('ano_mes'))
    print('documentos (e5ai, PN):'); print(eb.filter(c('company_id') == cid, c('especie') == 'PN', c('data_ref').is_between(w0, w1)).select('tipo_doc', 'doc_id', 'versao', 'data_ref', 'emitidas', 'q_normalizada', 'descartado_por_inconsistencia').sort('data_ref'))
    print('e04 (r39 -> e5ai), PN:')
    print(cda.filter(c('company_id') == cid, c('d').is_between(w0, w1)).select('ano_mes', 'finalidade', c('doc_PN').cast(pl.Utf8), 'ref_efetiva_PN', 'emitidas_PN').join(
          cdb.filter(c('company_id') == cid, c('d').is_between(w0, w1)).select('ano_mes', 'finalidade', c('doc_PN').cast(pl.Utf8).alias('doc_PN_e5ai'), c('emitidas_PN').alias('emitidas_PN_e5ai'),
          *[c(x) for x in ('n_eventos_repetidos_PN',) if x in cdb.columns]), on=['ano_mes', 'finalidade'], how='full', coalesce=True).sort('finalidade', 'ano_mes'))
pl.concat(dl, how='vertical_relaxed').write_csv(OUT + '/D_camada_quantidade_pn_mudancas.csv')
