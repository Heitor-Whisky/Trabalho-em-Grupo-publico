"""E5ai: prova do PR 138 (a640bacb: EVENTO_DE_CLASSE_UMA_VEZ e descartes da 021636 e da 016101) contra a _r39 (6598761f, que já tem o PR 136).
Itens 1 a 5 do pedido. Uso: e5ai_comparar.py <pacote_r39> <pacote_e5ai> <pares_linhas_que_aplicam.csv da E5ah> <saida> (lê A_registros_fora_do_acumulado.csv e A_documentos_e02_que_mudam.csv da saída de e5ai_pares.py)"""
import sys, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(40)
c = pl.col
PA, PB, E5AH, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('r39', A.shape, '| e5ai', B.shape, '| chaves', A.select(K).n_unique(), B.select(K).n_unique())
print('colunas novas:', sorted(set(B.columns) - set(A.columns)), '| sumidas:', sorted(set(A.columns) - set(B.columns)))
COM = [x for x in A.columns if x in B.columns and x not in K]
J = A.join(B, on=K, how='full', suffix='_b', coalesce=True)
print('linhas só numa das rodadas:', J.filter(c('d').is_null() | c('d_b').is_null()).height)
def igual(col):
    u, v = c(col), c(col + '_b')
    if A.schema[col].is_float():
        return u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False)
    return u.eq_missing(v)
J = J.with_columns([(~igual(col)).alias('dif__' + col) for col in COM])
cont = sorted([(col, J['dif__' + col].sum()) for col in COM if J['dif__' + col].sum() > 0], key=lambda t: -t[1])
print('colunas que mudam (linhas):'); [print(f'   {col}: {n}') for col, n in cont]
QTD = lambda e: [x for x in (f'emitidas_{e}', f'tes_{e}', f'circ_{e}', f'estado_{e}', f'q_{e}', f'me_{e}', f'doc_{e}') if x in COM]
L = []
for e in ('ON', 'PN'):
    rep = c(f'n_eventos_repetidos_{e}_b') if f'n_eventos_repetidos_{e}_b' in J.columns else (c(f'n_eventos_repetidos_{e}') if f'n_eventos_repetidos_{e}' in J.columns else pl.lit(0))
    s = J.filter(pl.any_horizontal([c('dif__' + x) for x in QTD(e)]))
    L.append(s.select(*K, 'd', pl.lit(e).alias('especie'), rep.fill_null(0).alias('n_eventos_repetidos'),
                      c(f'doc_{e}').cast(pl.Utf8).alias('doc_antes'), c(f'doc_{e}_b').cast(pl.Utf8).alias('doc_depois'),
                      c(f'tipo_doc_{e}').alias('tipo_antes'), c(f'tipo_doc_{e}_b').alias('tipo_depois'), c(f'ref_efetiva_{e}').alias('ref_antes'), c(f'ref_efetiva_{e}_b').alias('ref_depois'),
                      c(f'emitidas_{e}').alias('emitidas_antes'), c(f'emitidas_{e}_b').alias('emitidas_depois'), c(f'tes_{e}').alias('tes_antes'), c(f'tes_{e}_b').alias('tes_depois'),
                      c(f'circ_{e}').alias('circ_antes'), c(f'circ_{e}_b').alias('circ_depois'), c(f'estado_{e}').alias('estado_antes'), c(f'estado_{e}_b').alias('estado_depois'),
                      c(f'me_{e}').alias('me_antes'), c(f'me_{e}_b').alias('me_depois'),
                      c(f'evidencia_exclusao_{e}_b').alias('evidencia_exclusao_depois') if f'evidencia_exclusao_{e}' in COM else pl.lit(None).alias('evidencia_exclusao_depois'),
                      c(f'tesouraria_sem_o_cancelado_{e}').eq_missing(c(f'tesouraria_sem_o_cancelado_{e}_b')).not_().alias('marca_pr136_muda')))
X = pl.concat(L, how='vertical_relaxed')
SA_ = pl.read_csv(OUT + '/A_registros_fora_do_acumulado.csv', infer_schema_length=0); CIAS_A = SA_['company_id'].unique().to_list()
DD_ = pl.read_csv(OUT + '/A_documentos_e02_que_mudam.csv', infer_schema_length=0); DOCS_A = DD_['doc_id'].unique().to_list()
print('companhias do item A:', CIAS_A, '| documentos do e02 que mudam:', len(DOCS_A))
X = X.with_columns(causa=pl.when(c('n_eventos_repetidos') > 0).then(pl.lit('evento_repetido'))
                   .when((c('company_id') == 'BR_CVM_021636') & (c('doc_antes').is_in(['100847', '102792']) | c('doc_depois').is_in(['100847', '102792']))).then(pl.lit('descarte_021636'))
                   .when((c('company_id') == 'BR_CVM_016101') & (c('doc_antes').is_in(['148981']) | c('doc_depois').is_in(['148981']))).then(pl.lit('descarte_016101'))
                   .when(c('marca_pr136_muda')).then(pl.lit('pr136'))
                   .when(c('company_id').is_in(CIAS_A) & (c('doc_antes').is_in(DOCS_A) | c('doc_depois').is_in(DOCS_A))).then(pl.lit('acumulado_especie_documento_e02'))
                   .when(c('company_id').is_in(CIAS_A)).then(pl.lit('acumulado_especie_outra'))
                   .otherwise(pl.lit('sem_causa_conhecida')))
SEGD = B.select('company_id', 'finalidade', c('ano_mes').alias('ano_mes_seg'), c('doc_ON').cast(pl.Utf8).alias('doc_seg_ON'), c('doc_PN').cast(pl.Utf8).alias('doc_seg_PN'),
                c('emitidas_ON').alias('seg_ON'), c('emitidas_PN').alias('seg_PN'), c('tipo_doc_ON').alias('tipo_seg_ON'), c('tipo_doc_PN').alias('tipo_seg_PN')).sort('ano_mes_seg')
xs = []
for r in X.iter_rows(named=True):
    e = r['especie']
    t = SEGD.filter((c('company_id') == r['company_id']) & (c('finalidade') == r['finalidade']) & (c('ano_mes_seg') > r['ano_mes']) & (c(f'doc_seg_{e}') != (r['doc_depois'] or ''))).head(1)
    xs.append((t[f'doc_seg_{e}'][0], t[f'tipo_seg_{e}'][0], t['ano_mes_seg'][0], t[f'seg_{e}'][0]) if t.height else (None, None, None, None))
X = X.with_columns(pl.Series('doc_seguinte', [x[0] for x in xs], dtype=pl.Utf8), pl.Series('tipo_seguinte', [x[1] for x in xs], dtype=pl.Utf8),
                   pl.Series('ano_mes_seguinte', [x[2] for x in xs], dtype=pl.Utf8), pl.Series('emitidas_seguinte', [x[3] for x in xs], dtype=pl.Float64))
X = X.with_columns((c('emitidas_antes') / c('emitidas_seguinte')).alias('antes_sobre_seguinte'), (c('emitidas_depois') / c('emitidas_seguinte')).alias('depois_sobre_seguinte'))
X.write_csv(OUT + '/e5ai_linhas_que_mudam.csv')
print('\n### 1. linhas×espécie que mudam, por causa'); print(X.group_by('causa', 'especie').agg(pl.len().alias('linhas'), c('company_id').n_unique().alias('cias')).sort('causa', 'especie'))
print(X.group_by('causa', 'company_id', 'especie').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('causa', 'company_id'))
print(X.filter(~c('causa').is_in(['evento_repetido', 'descarte_021636', 'descarte_016101'])).select('company_id', 'ano_mes', 'finalidade', 'especie', 'causa', 'doc_antes', 'doc_depois', 'emitidas_antes', 'emitidas_depois',
      'circ_antes', 'circ_depois', 'doc_seguinte', 'ano_mes_seguinte', 'emitidas_seguinte', 'antes_sobre_seguinte', 'depois_sobre_seguinte').sort('company_id', 'finalidade', 'ano_mes', 'especie'))
# 2. evento repetido
ah = pl.read_csv(E5AH, infer_schema_length=0).filter(c('aplicacao') == 'razao_ao_quadrado').select('company_id', 'ano_mes').unique()
print('\nE5ah: linhas (company, ano_mes) ao quadrado:', ah.height)
rep = J.filter(c('n_eventos_repetidos_PN').fill_null(0) > 0)
print('linhas com n_eventos_repetidos_PN > 0:', rep.height, '| fora das 23 (company, ano_mes) da E5ah:', rep.join(ah, on=['company_id', 'ano_mes'], how='anti').height,
      '| das 23 sem repetido:', ah.join(rep.select('company_id', 'ano_mes'), on=['company_id', 'ano_mes'], how='anti').height)
seg = B.select('company_id', 'finalidade', 'ano_mes', c('doc_PN').cast(pl.Utf8).alias('doc_seg'), c('tipo_doc_PN').alias('tipo_seg'), c('ref_efetiva_PN').alias('ref_seg'), c('emitidas_PN').alias('emitidas_seg')).sort('company_id', 'finalidade', 'ano_mes')
R = rep.select(*K, c('doc_PN_b').cast(pl.Utf8).alias('doc'), c('ref_efetiva_PN_b').alias('ref'), c('emitidas_PN').alias('PN_antes'), c('emitidas_PN_b').alias('PN_depois'),
               c('n_eventos_repetidos_PN').alias('repetidos'), c('me_PN').alias('me_antes'), c('me_PN_b').alias('me_depois'))
nx = []
for r in R.iter_rows(named=True):
    s = seg.filter((c('company_id') == r['company_id']) & (c('finalidade') == r['finalidade']) & (c('ano_mes') > r['ano_mes']) & (c('doc_seg') != r['doc'])).head(1)
    nx.append(s.to_dicts()[0] if s.height else {'doc_seg': None, 'tipo_seg': None, 'ref_seg': None, 'emitidas_seg': None, 'ano_mes': None})
R = R.with_columns(pl.Series('doc_seg', [x['doc_seg'] for x in nx], dtype=pl.Utf8), pl.Series('tipo_seg', [x['tipo_seg'] for x in nx], dtype=pl.Utf8),
                   pl.Series('ano_mes_seg', [x['ano_mes'] for x in nx], dtype=pl.Utf8), pl.Series('PN_seg', [x['emitidas_seg'] for x in nx], dtype=pl.Float64))
R = R.with_columns((c('PN_depois') / c('PN_seg')).alias('depois_sobre_seguinte'), (c('PN_antes') / c('PN_seg')).alias('antes_sobre_seguinte'),
                   c('company_id').is_in(ah['company_id']).alias('cia_na_e5ah')).join(ah.with_columns(pl.lit(True).alias('na_e5ah')), on=['company_id', 'ano_mes'], how='left')
R.write_csv(OUT + '/e5ai_evento_repetido.csv'); print(R.sort('company_id', 'ano_mes'))
# 021490 04/2016: eventos e ON/PN
print('\n### 021490 2016')
ev = pl.read_parquet(PB + '/dados/eventos_ledger.parquet').filter((c('company_id') == 'BR_CVM_021490') & c('data_ex').dt.year().is_in([2016]))
print(ev.select('evento_id', 'classe', 'data_ex', 'label', 'razao', 'fontes', 'status_data_ex'))
print(B.filter((c('company_id') == 'BR_CVM_021490') & c('ano_mes').is_between(pl.lit('2016-01'), pl.lit('2016-08'))).select(*K, c('doc_ON').cast(pl.Utf8), 'ref_efetiva_ON', 'emitidas_ON', c('doc_PN').cast(pl.Utf8), 'ref_efetiva_PN', 'emitidas_PN', 'n_eventos_PN', 'n_eventos_repetidos_PN', 'evento_classe_sem_divisao_PN').sort('ano_mes'))
em = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet').filter((c('company_id') == 'BR_CVM_021490') & c('data_ref').cast(pl.Utf8).is_between(pl.lit('2015-10'), pl.lit('2016-12')))
print(em.select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'emitidas', 'emitidas_no_documento', 'descartado_por_inconsistencia').sort('data_ref', 'especie'))
# 3. 021636 e 4. 016101
for cia, de, ate in (('BR_CVM_021636', '2020-09', '2021-06'), ('BR_CVM_016101', '2025-03', '2025-08')):
    print('\n###', cia)
    for e in ('ON', 'PN'):
        cols = [f'doc_{e}', f'tipo_doc_{e}', f'ref_efetiva_{e}', f'emitidas_{e}', f'tes_{e}', f'circ_{e}', f'estado_{e}', f'evidencia_exclusao_{e}', f'anchor_afetada_por_exclusao_{e}']
        cols = [x for x in cols if x in COM]
        t = J.filter((c('company_id') == cia) & c('ano_mes').is_between(pl.lit(de), pl.lit(ate))).select(*K, *[c(x).alias(x.replace(f'_{e}', '') + '_A') for x in cols[:4]], *[c(x + '_b').alias(x.replace(f'_{e}', '') + '_B') for x in cols]).sort('finalidade', 'ano_mes')
        print(e); print(t)
        t.with_columns(pl.lit(e).alias('especie')).write_csv(f'{OUT}/e5ai_{cia[-6:]}_{e}.csv')
# 5. conferências
conf = []
for e in ('ON', 'PN'):
    for nome, cond in ((f'vira NA ({e})', (c(f'emitidas_{e}').is_not_null() & c(f'emitidas_{e}_b').is_null()) | (c(f'circ_{e}').is_not_null() & c(f'circ_{e}_b').is_null())),
                       (f'tesouraria negativa ({e})', c(f'tes_{e}_b') < 0)):
        s = J.filter(cond.fill_null(False)).select(*K, pl.lit(nome).alias('conferencia'), c(f'estado_{e}_b').alias('estado'))
        conf.append(s); print(nome, s.height)
on_rep = X.filter((c('especie') == 'ON') & (c('causa') == 'evento_repetido')); print('ON muda por evento repetido:', on_rep.height)
print('linhas com n_eventos_repetidos_ON > 0:', J.filter(c('n_eventos_repetidos_ON').fill_null(0) > 0).height)
conf.append(on_rep.select(*K, pl.lit('ON muda por evento repetido').alias('conferencia'), c('estado_depois').alias('estado')))
pl.concat(conf, how='vertical_relaxed').write_csv(OUT + '/e5ai_conferencias.csv')
