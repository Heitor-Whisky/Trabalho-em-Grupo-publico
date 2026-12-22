"""E5af: prova da chave TESOURARIA_SEM_O_CANCELADO (PR 136 8994b61e) contra a E5ac2 (PR 134 f0bd8150), que só difere por ela.
Itens 1 a 4 do pedido: linhas que mudam, contra o universo da E5ad, conferências e linhas com tesouraria_queda_sem_ato.
Uso: e5af_comparar.py <pacote_e5ac2> <pacote_e5af> <cancelamentos_curados.csv> <e5ad_saidas> <saida> <casos_sem_arquivo.csv da E5ae> <cancelamentos_curados_proposta.csv da E5ae>
Sem as emitidas do documento da tesouraria no pacote (020974, 022020, 020710, 022799), a queda vem do delta da E5ad."""
import sys, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(60)
c = pl.col
PA, PB, CUR, E5AD, OUT, SEMARQ, PROP = sys.argv[1:8]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
ler = lambda p: pl.read_parquet(p + '/dados/capitalizacao_documental.parquet')
A, B = ler(PA), ler(PB)
print('e5ac2', A.shape, '| e5af', B.shape, '| chaves únicas', A.select(K).n_unique(), B.select(K).n_unique())
print('colunas novas:', sorted(set(B.columns) - set(A.columns)), '| sumidas:', sorted(set(A.columns) - set(B.columns)))
# diferenças em qualquer coluna comum (fora as novas)
COM = [x for x in A.columns if x in B.columns and x not in K]
J = A.join(B, on=K, how='full', suffix='_b', coalesce=True)
print('linhas só numa das rodadas:', J.filter(c('d').is_null() | c('d_b').is_null()).height)
dif = []
for col in COM:
    u, v = c(col), c(col + '_b')
    if A.schema[col].is_float():
        ig = u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False)
    else:
        ig = u.eq_missing(v)
    dif.append((~ig).alias('dif__' + col))
J = J.with_columns(dif)
cont = sorted([(col, J['dif__' + col].sum()) for col in COM if J['dif__' + col].sum() > 0], key=lambda t: -t[1])
print('colunas que mudam (linhas):')
for col, n in cont:
    print(f'   {col}: {n}')
DIFQ = J.filter(pl.any_horizontal([c('dif__' + col) for col in COM])).select(K)
print('linhas (chave) com qualquer coluna comum diferente:', DIFQ.height)
ESP = ('ON', 'PN')
# emitidas do próprio documento da tesouraria, levadas à base de d pelos eventos de ações (mesma conta da E5ad)
EM = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet').select('company_id', 'especie', c('doc_id').cast(pl.Utf8), 'data_ref', 'emitidas') \
    .group_by('company_id', 'especie', 'doc_id', 'data_ref').agg(c('emitidas').last())
EV = pl.read_parquet(PB + '/dados/eventos_ledger.parquet').select('company_id', c('especie').alias('esp_ev'), 'data_ex', 'razao', 'label')
cur = pl.read_csv(CUR, infer_schema_length=0).with_columns(c('quantidade_cancelada').cast(pl.Float64), c('ref_tesouraria').str.to_date(), c('documento_data_entrega').str.to_date())
L = []
for e in ESP:
    s = J.filter(c(f'dif__circ_{e}') | c(f'dif__tes_{e}') | c(f'tesouraria_sem_o_cancelado_{e}').fill_null(False) | c(f'tesouraria_queda_sem_ato_{e}').fill_null(False))
    L.append(s.select(*K, 'd', 'a', pl.lit(e).alias('especie'),
        c(f'tesouraria_sem_o_cancelado_{e}').fill_null(False).alias('marca_sem_o_cancelado'), c(f'tesouraria_queda_sem_ato_{e}').fill_null(False).alias('marca_queda_sem_ato'),
        c(f'tesouraria_queda_sem_ato_{e}').is_null().alias('coluna_queda_sem_ato_nula'),
        c(f'tesouraria_cancelamento_doc_{e}').alias('documento'), c(f'tesouraria_antes_do_cancelamento_{e}').alias('tes_doc_antes_do_cancelamento'),
        c(f'tesouraria_data_prova_{e}_b').alias('data_prova'), c(f'tesouraria_prova_posterior_{e}_b').alias('prova_posterior'),
        c(f'tesouraria_data_prova_{e}').alias('data_prova_antes'), c(f'tesouraria_prova_posterior_{e}').alias('prova_posterior_antes'),
        c(f'emitidas_{e}').alias('emitidas_antes'), c(f'emitidas_{e}_b').alias('emitidas'),
        c(f'tes_{e}').alias('tes_antes'), c(f'tes_{e}_b').alias('tes_depois'), c(f'circ_{e}').alias('circ_antes'), c(f'circ_{e}_b').alias('circ_depois'),
        c(f'tes_doc_{e}_b').cast(pl.Utf8).alias('tes_doc'), c(f'tes_ref_{e}_b').alias('tes_ref'), c(f'tes_doc_{e}').cast(pl.Utf8).alias('tes_doc_antes'), c(f'tes_ref_{e}').alias('tes_ref_antes'),
        c(f'estado_{e}').alias('estado_antes'), c(f'estado_{e}_b').alias('estado_depois'), c('mktcap').alias('mktcap_antes') if 'mktcap' in A.columns else pl.lit(None).alias('mktcap_antes'),
        c('mktcap_b').alias('mktcap_depois') if 'mktcap' in A.columns else pl.lit(None).alias('mktcap_depois')))
X = pl.concat(L, how='vertical_relaxed').with_columns(c('tes_ref').cast(pl.Date), c('d').cast(pl.Date))
X = X.with_columns(muda=((c('tes_antes') - c('tes_depois')).abs() > 0.5).fill_null(c('tes_antes').is_null() != c('tes_depois').is_null())
                   | ((c('circ_antes') - c('circ_depois')).abs() > 0.5).fill_null(c('circ_antes').is_null() != c('circ_depois').is_null()))
X = X.with_row_index('i')
# emitidas próprias do documento da tesouraria na base de d
X = X.join(EM.rename({'doc_id': 'tes_doc', 'data_ref': 'tes_ref', 'emitidas': 'emitidas_doc_tes'}), on=['company_id', 'especie', 'tes_doc', 'tes_ref'], how='left')
ev = X.select('i', 'company_id', 'especie', 'tes_ref', 'd').join(EV, on='company_id').filter(
    (c('esp_ev').is_null() | (c('esp_ev') == c('especie'))) & (c('data_ex') > c('tes_ref')) & (c('data_ex') <= c('d')))
ev = ev.group_by('i').agg(c('razao').product().alias('razao_eventos'), c('label').str.join(';').alias('eventos'))
X = X.join(ev, on='i', how='left').with_columns(c('razao_eventos').fill_null(1.0))
u = pl.read_csv(E5AD + '/e5ad_universo.csv', infer_schema_length=0).select('company_id', 'especie', 'finalidade', 'ano_mes', 'classe', c('delta').cast(pl.Float64).alias('delta_e5ad'),
                                                                             c('ref_tes').alias('ref_tes_e5ad'))
X = X.join(u, on=['company_id', 'especie', 'finalidade', 'ano_mes'], how='left')
X = X.with_columns(fonte_queda=pl.when(c('emitidas_doc_tes').is_not_null()).then(pl.lit('emitidas_do_doc_da_tesouraria')).when(c('delta_e5ad').is_not_null()).then(pl.lit('delta_e5ad')))
X = X.with_columns(emitidas_proprias=pl.coalesce(c('emitidas_doc_tes') * c('razao_eventos'), c('emitidas') - c('delta_e5ad')))
X = X.with_columns(queda_emitidas=c('emitidas_proprias') - c('emitidas'), tirado=c('tes_antes') - c('tes_depois'))
# o curado que a regra usou: mesmo documento e mesma referência
X = X.join(cur.select('company_id', 'especie', c('ref_tesouraria').alias('tes_ref'), c('numProtocolo').alias('documento'), c('quantidade_cancelada').alias('q_csv'),
                      c('documento_data_entrega').alias('entrega_doc'), 'efeito', 'documento_tipo'), on=['company_id', 'especie', 'tes_ref', 'documento'], how='left')
X = X.with_columns(q_csv_d=c('q_csv') * c('razao_eventos'))
X = X.with_columns(caso=pl.when(~c('marca_sem_o_cancelado')).then(None)
                   .when((c('q_csv_d') / c('queda_emitidas') - 1).abs() <= 0.005).then(pl.lit('igual'))
                   .when(c('q_csv_d') > c('queda_emitidas')).then(pl.lit('ato_maior_que_a_queda')).otherwise(pl.lit('outro')))
X = X.with_columns(tirado_esperado=pl.when(c('caso') == 'igual').then(c('queda_emitidas')).when(c('caso') == 'ato_maior_que_a_queda').then(c('q_csv_d')))
# universo da E5ad
X = X.with_columns(no_universo=c('classe').is_not_null(), esperada=(c('classe').is_not_null() & (c('classe') != 'contradita')) | (c('company_id') == 'BR_CVM_021130'))
col1 = ['company_id', 'especie', 'finalidade', 'ano_mes', 'd', 'a', 'muda', 'marca_sem_o_cancelado', 'marca_queda_sem_ato', 'caso', 'documento', 'documento_tipo', 'entrega_doc',
        'data_prova', 'prova_posterior', 'data_prova_antes', 'prova_posterior_antes', 'tes_doc', 'tes_ref', 'tes_doc_antes_do_cancelamento', 'tes_antes', 'tes_depois', 'tirado', 'tirado_esperado',
        'circ_antes', 'circ_depois', 'emitidas', 'emitidas_proprias', 'queda_emitidas', 'fonte_queda', 'q_csv', 'q_csv_d', 'razao_eventos', 'eventos', 'estado_antes', 'estado_depois',
        'mktcap_antes', 'mktcap_depois', 'classe', 'delta_e5ad', 'no_universo', 'esperada']
X = X.sort('company_id', 'especie', 'finalidade', 'ano_mes')
M = X.filter(c('muda') | c('marca_sem_o_cancelado'))
M.select(col1).write_csv(OUT + '/e5af_linhas_que_mudam.csv')
print('\n### 1) linhas×espécie que mudam ou levam a marca:', M.height, '| linhas (chave):', M.select(K).n_unique(), '| companhias:', M['company_id'].n_unique(),
      '| por finalidade:', M.group_by('finalidade').len().sort('finalidade').rows(), '| caso:', M.group_by('caso').len().sort('caso').rows())
print(M.group_by('company_id', 'especie', 'tes_ref', 'caso').agg(pl.len().alias('n'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'), c('documento').first(),
      c('queda_emitidas').first().round(0), c('q_csv_d').first().round(0), c('prova_posterior').any()).sort('company_id', 'especie', 'tes_ref'))
# 2) contra a E5ad
print('\n### 2) contra a E5ad')
U = u.filter(c('classe') != 'contradita')
mm = M.filter(c('finalidade') == 'mensal') if False else M
exp = U.join(M.select('company_id', 'especie', 'finalidade', 'ano_mes', 'marca_sem_o_cancelado'), on=['company_id', 'especie', 'finalidade', 'ano_mes'], how='left')
falta = exp.filter(~c('marca_sem_o_cancelado').fill_null(False))
print('universo não contradito:', U.height, '| marcadas:', exp.height - falta.height, '| faltam:', falta.height)
fz = falta.join(X.select('company_id', 'especie', 'finalidade', 'ano_mes', 'marca_queda_sem_ato', 'tes_ref', 'tes_doc', 'queda_emitidas', 'tes_antes'), on=['company_id', 'especie', 'finalidade', 'ano_mes'], how='left')
fz.write_csv(OUT + '/e5af_faltam.csv'); print(fz)
sob = M.filter(~c('esperada'))
sob.select(col1).write_csv(OUT + '/e5af_sobram.csv')
print('marcadas/mudadas fora das 146+6:', sob.height); print(sob.select('company_id', 'especie', 'finalidade', 'ano_mes', 'muda', 'marca_sem_o_cancelado', 'caso', 'classe', 'tes_ref', 'documento', 'queda_emitidas', 'q_csv_d'))
EXPK = pl.concat([U.select('company_id', 'finalidade', 'ano_mes'), M.filter(c('company_id') == 'BR_CVM_021130').select('company_id', 'finalidade', 'ano_mes')]).unique()
foraK = DIFQ.join(EXPK, on=['company_id', 'finalidade', 'ano_mes'], how='anti')
print('linhas (chave) com qualquer coluna diferente fora das 146+6:', foraK.height); print(foraK)
r21 = M.filter(c('company_id') == 'BR_CVM_021130')
print('021130:', r21.height, r21.select('especie', 'finalidade', 'ano_mes', 'caso', 'documento').rows())
# 3) conferências
print('\n### 3) conferências')
ch = {
    'muda_sem_marca': M.filter(c('muda') & ~c('marca_sem_o_cancelado')),
    'marca_sem_mudar': M.filter(~c('muda') & c('marca_sem_o_cancelado')),
    'vira_NA': X.filter(c('circ_antes').is_not_null() & c('circ_depois').is_null() | c('tes_antes').is_not_null() & c('tes_depois').is_null() | (c('estado_antes') != c('estado_depois'))),
    'tesouraria_negativa': X.filter(c('tes_depois') < 0),
    'tirado_diferente_do_esperado': M.filter(c('marca_sem_o_cancelado') & ((c('tirado') / c('tirado_esperado') - 1).abs() > 0.005).fill_null(True)),
    'igual_circ_fora_de_0_5pct': M.filter((c('caso') == 'igual') & ((c('circ_depois') / (c('emitidas_proprias') - c('tes_antes')) - 1).abs() > 0.005).fill_null(True)),
    'maior_circ_fora_de_0_5pct': M.filter((c('caso') == 'ato_maior_que_a_queda') & ((c('circ_depois') / (c('emitidas_proprias') - c('tes_antes') + (c('q_csv_d') - c('queda_emitidas'))) - 1).abs() > 0.005).fill_null(True)),
    'caso_outro': M.filter(c('caso') == 'outro'),
    'ato_entregue_depois_de_a_no_caso_maior': M.filter((c('caso') == 'ato_maior_que_a_queda') & (c('entrega_doc') > c('a'))),
}
for k, v in ch.items():
    print(f'{k}: {v.height}')
    if v.height:
        print(v.select('company_id', 'especie', 'finalidade', 'ano_mes', 'caso', 'documento', 'tes_antes', 'tes_depois', 'tirado', 'tirado_esperado', 'circ_antes', 'circ_depois', 'emitidas_proprias', 'queda_emitidas', 'q_csv_d').head(40))
pl.concat([v.select(pl.lit(k).alias('conferencia'), 'company_id', 'especie', 'finalidade', 'ano_mes') for k, v in ch.items()], how='vertical_relaxed').write_csv(OUT + '/e5af_conferencias.csv')
# 4) tesouraria_queda_sem_ato
print('\n### 4) tesouraria_queda_sem_ato')
Q = X.filter(c('marca_queda_sem_ato')).with_columns(pct_circ=c('queda_emitidas') / c('circ_depois') * 100)
IP = pl.read_parquet(E5AD + '/f_ipe.parquet').with_columns(txt=pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' | ', ignore_nulls=True))
low = c('txt').str.to_lowercase()
canc = low.str.contains('cancel') & (low.str.contains('tesouraria') | low.str.contains(r'cancel\w*\s+(de\s+)?([\d\.]+\s+)?(\w+\s+)?a[cç][oõ]es'))
G = Q.group_by('company_id', 'especie', 'tes_ref', 'tes_doc').agg(pl.len().alias('linhas'), c('ano_mes').unique().sort().str.join(' ').alias('meses'),
                                                                    c('finalidade').unique().sort().str.join('/').alias('finalidades'),
                                                                    c('queda_emitidas').round(0).unique().sort().cast(pl.Int64).cast(pl.Utf8).str.join('/').alias('queda'),
                                                                    c('pct_circ').max().round(3).alias('pct_circ_max'), c('d').max().alias('d_max'), c('classe').drop_nulls().unique().str.join('/').alias('classe_e5ad'))
ip = G.select('company_id', 'tes_ref', 'd_max').join(IP.filter(canc), on='company_id').filter((pl.coalesce('data_ref', 'entrega') > c('tes_ref')) & (pl.coalesce('data_ref', 'entrega') <= c('d_max')))
ip = ip.group_by('company_id', 'tes_ref').agg(pl.len().alias('atos_no_indice'), pl.format('{} {} {}', c('num_protocolo'), c('entrega'), c('Assunto')).str.join(' || ').alias('atos'))
sa = pl.read_csv(SEMARQ, infer_schema_length=0).select('company_id', 'especie', c('ref_tesouraria').str.to_date().alias('tes_ref'), c('situacao').alias('situacao_e5ae'),
                                                      c('atos_de_cancelamento_no_indice_ipe').alias('atos_indice_ipe_e5ae'), c('motivo').alias('motivo_e5ae'))
G = G.join(sa, on=['company_id', 'especie', 'tes_ref'], how='left')
G = G.join(ip, on=['company_id', 'tes_ref'], how='left').with_columns(c('atos_no_indice').fill_null(0).alias('atos_no_cache_f_ipe'),
                                                                      companhia_no_cache_ipe=c('company_id').is_in(IP['company_id'].unique().implode())).sort('company_id', 'especie', 'tes_ref')
G.write_csv(OUT + '/e5af_queda_sem_ato.csv')
G = G.with_columns(atos_no_indice=pl.max_horizontal(c('atos_no_cache_f_ipe'), c('atos_indice_ipe_e5ae').fill_null('').str.count_matches(r'(^|\|\| )\d{6,} ')))
G.write_csv(OUT + '/e5af_queda_sem_ato.csv')
print('linhas×espécie:', Q.height, '| grupos:', G.height, '| com ato no índice:', G.filter(c('atos_no_indice') > 0).height)
print(G.drop('atos', 'atos_indice_ipe_e5ae', 'motivo_e5ae')); print(G.select('company_id', 'atos_indice_ipe_e5ae', 'motivo_e5ae').rows())
X.select(col1).write_parquet(OUT + '/e5af_x.parquet')

# CSV da E5ae contra o do PR 136 (quantidade do ato e documento)
print('\n### CSV da E5ae contra o do PR')
a_ = pl.read_csv(PROP, infer_schema_length=0).group_by('company_id', 'especie', 'ref_tesouraria').agg(c('quantidade_no_ato').unique().str.join('/'), c('numProtocolo').unique().str.join('/'))
b_ = pl.read_csv(CUR, infer_schema_length=0).select('company_id', 'especie', 'ref_tesouraria', c('quantidade_cancelada').alias('q_pr'), c('numProtocolo').alias('doc_pr'))
j_ = a_.join(b_, on=['company_id', 'especie', 'ref_tesouraria'], how='full', coalesce=True)
d_ = j_.filter(c('q_pr').is_null() | c('quantidade_no_ato').is_null() | (c('q_pr') != c('quantidade_no_ato')) | (c('doc_pr') != c('numProtocolo')))
print('chaves:', a_.height, 'na E5ae,', b_.height, 'no PR | diferentes:', d_.height); print(d_)
d_.write_csv(OUT + '/e5af_csv_e5ae_contra_pr.csv')
