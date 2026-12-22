"""E5ad: cancelamento de ações em tesouraria com recompra no meio, que a regra do PR 134 não pega. Provas 1 a 4, valores (a) e (b), controle.
Uso: e5ad_medir.py <diag_motivos.csv> <pacote e5ac2> <fontes (saída do e5ad_fontes)> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(50)
c = pl.col
DIAG, PAC, F, OUT = sys.argv[1:5]
NUM = ('delta', 'delta_pct', 'dias', 'emitidas_proprias', 'q_linha', 'razao', 'tes_levada', 'tes_seg_levada')
dg = pl.read_csv(DIAG, infer_schema_length=0).with_columns(*[c(x).cast(pl.Float64) for x in NUM], *[c(x).str.to_date(strict=False) for x in ('a', 'd', 'ref_anc', 'ref_tes', 'seg_ref')])
cabe = (c('delta') < 0) & (c('delta').abs() <= 1.01 * c('tes_levada'))
U = dg.filter((c('motivo') == 'seguinte_nao_confirma') & cabe).with_columns(grupo=pl.lit('universo'))
U4 = dg.filter((c('motivo') == 'seguinte_a_mais_de_400_dias') & cabe).with_columns(grupo=pl.lit('mais_de_400_dias'))
CT = dg.filter((c('motivo') == 'marcada') & (c('delta') < 0)).with_columns(grupo=pl.lit('controle_e5ac'))
KL = ['company_id', 'ano_mes', 'finalidade']
for n, x in (('universo', U), ('mais de 400 dias', U4), ('controle (marcadas em queda)', CT)):
    print(f'{n}: linhas×espécie {x.height}, linhas {x.select(KL).n_unique()}, companhias {x["company_id"].n_unique()}')
print('\ncontagens (sem detalhe):')
d0 = dg.filter(c('delta').is_not_null())
print('  delta < 0 que NÃO cabe na tesouraria (|delta| > 1,01 × tesouraria levada), |delta| > 1%:', d0.filter((c('delta') < 0) & ~cabe & (c('motivo') != 'delta_ate_1pct')).height,
      d0.filter((c('delta') < 0) & ~cabe & (c('motivo') != 'delta_ate_1pct')).group_by('motivo').len().sort('len', descending=True).rows())
print('  |delta| até 1% (motivo delta_ate_1pct):', d0.filter(c('motivo') == 'delta_ate_1pct').height, '| delas com delta < 0:', d0.filter((c('motivo') == 'delta_ate_1pct') & (c('delta') < 0)).height,
      '| delta = 0:', d0.filter((c('motivo') == 'delta_ate_1pct') & (c('delta') == 0)).height)

X = pl.concat([U, U4, CT]).with_columns(lo=pl.min_horizontal('ref_tes', 'ref_anc'), hi=pl.max_horizontal('ref_tes', 'ref_anc'), q=c('delta').abs(),
                                        tes_a=c('tes_levada') + c('delta')).with_row_index('i')
ev = pl.read_parquet(PAC + '/dados/eventos_ledger.parquet').select('company_id', c('especie').alias('esp_ev'), 'data_ex', 'razao', 'label')
evx = X.select('i', 'company_id', 'especie', 'lo', 'd').join(ev, on='company_id').filter((c('esp_ev').is_null() | (c('esp_ev') == c('especie'))) & (c('data_ex') > c('lo')) & (c('data_ex') <= c('d')))
evx = evx.group_by('i').agg(c('label').str.join(';').alias('eventos_entre_lo_e_d'))
X = X.join(evx, on='i', how='left')

# --- 1: movimentação ---
MOV = pl.read_parquet(F + '/f_movimentacao.parquet').filter(c('especie').is_not_null())
MOV = MOV.group_by('company_id', 'especie', 'ex_ini', 'ex_fim', 'doc', 'fonte').agg(c('inicial', 'aquisicao', 'alienacao', 'cancelamento', 'final').sum(), c('entrega').min())
MOV = MOV.sort('entrega').unique(['company_id', 'especie', 'ex_ini', 'ex_fim', 'doc'], keep='first')
mj = X.select('i', 'company_id', 'especie', 'lo', 'hi', 'q').join(MOV, on=['company_id', 'especie']).filter((c('ex_fim') > c('lo')) & (c('ex_ini') <= c('hi')))
mj = mj.with_columns(bate=((c('cancelamento') - c('q')).abs() <= 0.005 * c('q')), identidade_ok=((c('inicial') + c('aquisicao') - c('alienacao') - c('cancelamento') - c('final')).abs() <= 1))
# por exercício, o relato do documento mais recente
ult = mj.sort('entrega').group_by('i', 'ex_ini', 'ex_fim').agg(c('cancelamento').last().alias('canc_ult'), c('doc').last().alias('doc_ult'), c('entrega').last().alias('entrega_ult'),
                                                                c('bate').any().alias('algum_doc_bate'), c('entrega').filter(c('bate')).min().alias('entrega_bate'),
                                                                c('doc').filter(c('bate')).first().alias('doc_bate'), c('identidade_ok').filter(c('bate')).first().alias('identidade_bate'),
                                                                pl.format('{}+{}-{}-{}={}', c('inicial'), c('aquisicao'), c('alienacao'), c('cancelamento'), c('final')).filter(c('bate')).first().alias('conta_bate'))
t1 = ult.group_by('i').agg(c('ex_ini').min().alias('mov_ex_ini'), c('ex_fim').max().alias('mov_ex_fim'), c('canc_ult').sum().alias('canc_soma'), c('ex_fim').len().alias('n_exercicios'),
                           c('algum_doc_bate').any().alias('um_exercicio_bate'), c('entrega_bate').min().alias('t1_entrega_exercicio'),
                           pl.format('{}..{}', c('ex_ini'), c('ex_fim')).filter(c('algum_doc_bate')).first().alias('t1_exercicio'), c('doc_bate').filter(c('algum_doc_bate')).first().alias('t1_doc'),
                           c('identidade_bate').filter(c('algum_doc_bate')).first().alias('t1_identidade_ok'), c('conta_bate').filter(c('algum_doc_bate')).first().alias('t1_conta'),
                           c('entrega_ult').max().alias('entrega_soma'),
                           pl.format('{}..{}:{}', c('ex_ini'), c('ex_fim'), c('canc_ult')).sort_by('ex_fim').str.join(' | ').alias('cancelamentos_por_exercicio'))
X = X.join(t1, on='i', how='left').with_columns(soma_bate=((c('canc_soma') - c('q')).abs() <= 0.005 * c('q')).fill_null(False), um_exercicio_bate=c('um_exercicio_bate').fill_null(False))
cobre = (c('mov_ex_ini') <= c('lo') + pl.duration(days=1)) & (c('mov_ex_fim') >= c('hi'))
X = X.with_columns(teste1=pl.when(c('um_exercicio_bate')).then(pl.lit('confirma_exercicio')).when(c('soma_bate')).then(pl.lit('confirma_soma'))
                   .when(c('canc_soma').is_null()).then(pl.lit('sem_movimentacao'))
                   .when(c('canc_soma') >= 0.995 * c('q')).then(pl.lit('inclui_cancelamento_maior'))
                   .when(cobre.fill_null(False) & (c('canc_soma') == 0)).then(pl.lit('contradiz_cancelamento_zero'))
                   .when(cobre.fill_null(False)).then(pl.lit('contradiz_cancelamento_menor'))
                   .otherwise(pl.lit('cobertura_incompleta')),
                   t1_data=pl.when(c('um_exercicio_bate')).then(c('t1_entrega_exercicio')).when(c('soma_bate')).then(c('entrega_soma')))

# --- 2: redução de capital (FRE 17.x) e fluxos do e02 ---
RED = pl.read_parquet(F + '/f_reducoes.parquet')
rj = []
for e in ('ON', 'PN'):
    rj.append(X.filter(c('especie') == e).select('i', 'company_id', 'lo', 'hi', 'q').join(RED.select('company_id', 'deliberacao', 'data_reducao', c(f'q_{e}').alias('qr'), 'forma', 'razao', 'doc', 'entrega', 'fonte'), on='company_id'))
rj = pl.concat(rj).with_columns(dt=pl.coalesce('data_reducao', 'deliberacao')).filter((c('dt') > c('lo') - pl.duration(days=1)) & (c('dt') <= c('hi')) & ((c('qr') - c('q')).abs() <= 0.005 * c('q')))
t2 = rj.sort('entrega').group_by('i').agg(c('entrega').min().alias('t2_entrega'), c('dt').first().alias('t2_data_reducao'), c('qr').first().alias('t2_quantidade'),
                                          c('forma').first().str.slice(0, 80).alias('t2_forma'), c('doc').first().alias('t2_doc'), c('fonte').first().alias('t2_fonte'))
FL = pl.read_parquet(PAC + '/dados/acoes_docs_fluxos.parquet').filter(~c('duplicata_de_bonificacao') & (c('delta') < 0)).select('company_id', 'especie', 'data', c('delta').alias('dfl'), 'tipo_fluxo', c('doc_id').cast(pl.Utf8).alias('doc_fluxo'), 'publicado_em')
fj = X.select('i', 'company_id', 'especie', 'lo', 'hi', 'q').join(FL, on=['company_id', 'especie']).filter((c('data') > c('lo')) & (c('data') <= c('hi')))
fj = fj.with_columns(bate=((c('dfl').abs() - c('q')).abs() <= 0.005 * c('q')))
t2f = fj.group_by('i').agg(c('bate').any().alias('fluxo_bate'), c('publicado_em').filter(c('bate')).min().alias('t2f_entrega'),
                           pl.format('{}:{}:{}', c('data'), c('tipo_fluxo'), c('dfl')).str.join(' | ').alias('fluxos_negativos_no_intervalo'))
X = X.join(t2, on='i', how='left').join(t2f, on='i', how='left').with_columns(c('fluxo_bate').fill_null(False))

# --- 3: IPE ---
IP = pl.read_parquet(F + '/f_ipe.parquet').with_columns(txt=pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' ', ignore_nulls=True).str.to_lowercase())
IP = IP.filter(c('txt').str.contains('cancel') & (c('txt').str.contains('tesouraria') | c('txt').str.contains(r'cancel\w*\s+(de\s+)?([\d\.]+\s+)?(\w+\s+)?a[cç][oõ]es')))
ij = X.select('i', 'company_id', 'lo', 'hi').join(IP, on='company_id').filter((pl.coalesce('data_ref', 'entrega') > c('lo')) & (pl.coalesce('data_ref', 'entrega') <= c('hi')))
t3 = ij.sort('entrega').group_by('i').agg(c('entrega').min().alias('t3_entrega'), c('len').len().alias('t3_n') if False else pl.len().alias('t3_n'),
                                          pl.format('{} {} {}: {}', c('num_protocolo'), c('entrega'), c('Tipo'), c('Assunto')).head(3).str.join(' | ').str.slice(0, 300).alias('t3_atos'))
X = X.join(t3, on='i', how='left')

# --- 4: o próprio documento da âncora ---
P15 = pl.read_parquet(F + '/f_15_1_tesouraria.parquet')
p4 = []
for e in ('ON', 'PN'):
    p4.append(X.filter(c('especie') == e).select('i', 'doc_anc').join(P15.select(c('doc').cast(pl.Utf8).alias('doc_anc'), c(f'tes15_{e}').alias('tes15'), c('entrega').alias('t4_entrega_15')), on='doc_anc'))
p4 = pl.concat(p4).group_by('i').agg(c('tes15').first(), c('t4_entrega_15').first())
ma = MOV.select('company_id', 'especie', c('doc').cast(pl.Utf8).alias('doc_anc'), 'ex_fim', c('final').alias('final_anc'), c('entrega').alias('t4_entrega_mov'))
ma = X.select('i', 'company_id', 'especie', 'doc_anc', 'ref_anc').join(ma, on=['company_id', 'especie', 'doc_anc']).filter(c('ex_fim') <= c('ref_anc')).sort('ex_fim').group_by('i').agg(c('final_anc').last(), c('ex_fim').last().alias('ex_fim_anc'), c('t4_entrega_mov').last())
X = X.join(p4, on='i', how='left').join(ma, on='i', how='left')
perto = lambda u, v: ((u - v).abs() <= 0.01 * pl.max_horizontal(v.abs(), pl.lit(1.0)))
X = X.with_columns(t4_15_bate=perto(c('tes15'), c('tes_a')).fill_null(False), t4_mov_bate=perto(c('final_anc'), c('tes_a')).fill_null(False),
                   t4_15_mostra_antiga=perto(c('tes15'), c('tes_levada')).fill_null(False), t4_15_igual_seguinte=perto(c('tes15'), c('tes_seg_levada')).fill_null(False))
X = X.with_columns(t4_data=pl.when(c('t4_15_bate')).then(c('t4_entrega_15')).when(c('t4_mov_bate')).then(c('t4_entrega_mov')))

# --- classificação ---
X = X.with_columns(p1=c('teste1').str.starts_with('confirma'), p2=c('t2_entrega').is_not_null() | c('fluxo_bate'), p4=c('t4_15_bate') | c('t4_mov_bate'))
X = X.with_columns(provada_por=pl.concat_str(pl.when(c('p1')).then(pl.lit('1_movimentacao')), pl.when(c('p2')).then(pl.lit('2_reducao')), pl.when(c('p4')).then(pl.lit('4_documento_da_ancora')), separator='+', ignore_nulls=True),
                   data_prova=pl.min_horizontal(pl.when(c('p1')).then(c('t1_data')), pl.when(c('p2')).then(pl.min_horizontal('t2_entrega', 't2f_entrega')), pl.when(c('p4')).then(c('t4_data'))))
X = X.with_columns(classe=pl.when(c('provada_por') != '').then(pl.lit('provada')).when(c('teste1').str.starts_with('contradiz')).then(pl.lit('contradita')).otherwise(pl.lit('sem_prova')),
                   prova_posterior=c('data_prova') > c('a'), indicio_ipe=c('t3_n').is_not_null())

# --- 5: valores (a) e (b) ---
EM = pl.read_parquet(PAC + '/dados/acoes_docs_emitidas.parquet').select('company_id', 'especie', c('doc_id').cast(pl.Utf8), 'data_ref', 'emitidas')
TE = pl.read_parquet(PAC + '/dados/acoes_docs_tesouraria.parquet').select('company_id', 'especie', c('doc_id').cast(pl.Utf8), 'data_ref', 'tesouraria')
em1 = EM.group_by('company_id', 'especie', 'doc_id', 'data_ref').agg(c('emitidas').last()); te1 = TE.group_by('company_id', 'especie', 'doc_id', 'data_ref').agg(c('tesouraria').last())
X = X.join(em1.rename({'doc_id': 'doc_anc', 'data_ref': 'ref_anc', 'emitidas': 'em_anc'}), on=['company_id', 'especie', 'doc_anc', 'ref_anc'], how='left') \
     .join(te1.rename({'doc_id': 'doc_anc', 'data_ref': 'ref_anc', 'tesouraria': 'tes_anc'}), on=['company_id', 'especie', 'doc_anc', 'ref_anc'], how='left') \
     .join(em1.rename({'doc_id': 'seg_doc', 'data_ref': 'seg_ref', 'emitidas': 'em_seg'}), on=['company_id', 'especie', 'seg_doc', 'seg_ref'], how='left') \
     .join(te1.rename({'doc_id': 'seg_doc', 'data_ref': 'seg_ref', 'tesouraria': 'tes_seg'}), on=['company_id', 'especie', 'seg_doc', 'seg_ref'], how='left')
X = X.with_columns(circ_a=c('q_linha') - c('tes_a'), circ_b=c('q_linha') - c('tes_seg_levada'), circ_doc_anc=c('em_anc') - pl.coalesce('tes_anc', 'tes15'), circ_doc_seg=c('em_seg') - c('tes_seg'))
X = X.with_columns(dif_a_b_pct=(c('circ_a') / c('circ_b') - 1) * 100, dif_a_doc_anc_pct=(c('circ_a') / c('circ_doc_anc') - 1) * 100, dif_a_doc_seg_pct=(c('circ_a') / c('circ_doc_seg') - 1) * 100,
                   dif_b_doc_seg_pct=(c('circ_b') / c('circ_doc_seg') - 1) * 100)
COLS = ['grupo', 'company_id', 'especie', 'finalidade', 'ano_mes', 'a', 'd', 'doc_tes', 'ref_tes', 'doc_anc', 'ref_anc', 'seg_doc', 'seg_ref', 'dias', 'q_linha', 'emitidas_proprias',
        'tes_levada', 'delta', 'delta_pct', 'tes_seg_levada', 'razao', 'eventos_entre_lo_e_d', 'classe', 'provada_por', 'data_prova', 'prova_posterior',
        'teste1', 'cancelamentos_por_exercicio', 't1_exercicio', 't1_doc', 't1_data', 't1_conta', 't1_identidade_ok',
        't2_data_reducao', 't2_quantidade', 't2_forma', 't2_doc', 't2_fonte', 't2_entrega', 'fluxo_bate', 't2f_entrega', 'fluxos_negativos_no_intervalo',
        'indicio_ipe', 't3_n', 't3_entrega', 't3_atos', 'tes15', 't4_entrega_15', 't4_15_bate', 't4_15_mostra_antiga', 't4_15_igual_seguinte', 'final_anc', 'ex_fim_anc', 't4_mov_bate',
        'tes_a', 'circ_a', 'circ_b', 'dif_a_b_pct', 'circ_doc_anc', 'dif_a_doc_anc_pct', 'circ_doc_seg', 'dif_a_doc_seg_pct', 'dif_b_doc_seg_pct']
X = X.sort('grupo', 'company_id', 'especie', 'ano_mes')
for g in ('universo', 'mais_de_400_dias', 'controle_e5ac'):
    Y = X.filter(c('grupo') == g)
    Y.select(COLS).write_csv(f'{OUT}/e5ad_{g}.csv')
    print(f'\n### {g}: {Y.height} linhas×espécie, {Y.select(KL).n_unique()} linhas, {Y["company_id"].n_unique()} companhias')
    print('classe:', Y.group_by('classe').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('classe').rows())
    print('provada por:', Y.filter(c('classe') == 'provada').group_by('provada_por').len().sort('len', descending=True).rows())
    print('teste 1:', Y.group_by('teste1').len().sort('len', descending=True).rows())
    print('teste 2: redução do FRE', Y.filter(c('t2_entrega').is_not_null()).height, '| fluxo do e02', Y.filter(c('fluxo_bate')).height,
          '| teste 3 (indício IPE):', Y.filter(c('indicio_ipe')).height, '| teste 4: 15.1', Y.filter(c('t4_15_bate')).height, 'movimentação da âncora', Y.filter(c('t4_mov_bate')).height,
          '| 15.1 da âncora mostra a antiga:', Y.filter(c('t4_15_mostra_antiga')).height, '| âncora com 15.1 nos dados abertos:', Y.filter(c('tes15').is_not_null()).height, '| 15.1 da âncora igual à posição seguinte:', Y.filter(c('t4_15_igual_seguinte')).height, '| sem bater nem mostrar a antiga:', Y.filter(c('tes15').is_not_null() & ~c('t4_15_bate') & ~c('t4_15_mostra_antiga')).height)
    print('intervalo da redução depois de 2022 (FRE sem movimentação de tesouraria):', Y.filter(c('lo') >= pl.date(2022, 1, 1)).height, '| teste 1 sem movimentação com intervalo até 2021:', Y.filter((c('teste1') == 'sem_movimentacao') & (c('lo') < pl.date(2022, 1, 1))).height)
    print('provadas com prova posterior a a:', Y.filter((c('classe') == 'provada') & c('prova_posterior')).height, 'de', Y.filter(c('classe') == 'provada').height)
    print('identidade da movimentação no exercício que bate: ok', Y.filter(c('t1_identidade_ok') == True).height, '| não', Y.filter(c('t1_identidade_ok') == False).height)
    print('tesouraria (a) negativa (|delta| acima da tesouraria, até 1%):', Y.filter(c('tes_a') < 0).height)
    print('com evento entre lo e d:', Y.filter(c('eventos_entre_lo_e_d').is_not_null()).height)
    print('(a) e (b) diferem mais de 1% na circulação:', Y.filter(c('dif_a_b_pct').abs() > 1).height, '| (a) contra o documento da âncora > 1%:', Y.filter(c('dif_a_doc_anc_pct').abs() > 1).height,
          'de', Y.filter(c('dif_a_doc_anc_pct').is_not_null()).height, '| (a) contra o seguinte > 1%:', Y.filter(c('dif_a_doc_seg_pct').abs() > 1).height, 'de', Y.filter(c('dif_a_doc_seg_pct').is_not_null()).height,
          '| (b) contra o seguinte > 1%:', Y.filter(c('dif_b_doc_seg_pct').abs() > 1).height)
    if g != 'controle_e5ac':
        print(Y.group_by('company_id', 'especie').agg(c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'), pl.len().alias('n'), c('classe').unique().sort().str.join('/').alias('classe'),
              c('provada_por').unique().sort().str.join('/').alias('por'), c('data_prova').min(), c('delta_pct').first().round(4), c('teste1').first()).sort('company_id'))
print('FIM')
