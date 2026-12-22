"""E5ac: compara capitalizacao_documental da rodada f0bd8150 (e5ac2) com a da _r34 (itens a a l do pedido), com a rodada 2dd36279 (e5ac, item i),
com a E5ab (p2_assinatura.csv) e com o motivo por linha do diagnóstico (diag_motivos.csv).
Uso: e5ac_comparar.py <r34> <e5ac> <e5ac2> <e5aa2> <e5ab_saidas> <diag_motivos.csv> <saida>"""
import sys, os, math
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(60); pl.Config.set_tbl_width_chars(250)
c = pl.col
R34, AC1, AC2, AA2, E5AB, DIAG, OUT = sys.argv[1:8]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
ESP = ('ON', 'PN')
ler = lambda p: pl.read_parquet(p + '/dados/capitalizacao_documental.parquet')
A, B, B1, Z = ler(R34), ler(AC2), ler(AC1), ler(AA2)
for n, x in (('r34', A), ('e5ac', B1), ('e5ac2', B), ('e5aa2', Z)):
    print(n, x.shape, 'chaves únicas:', x.select(K).n_unique())
NOVAS = sorted(set(B.columns) - set(A.columns))
COMUNS = [x for x in A.columns if x in B.columns and x not in K]
print('colunas novas:', NOVAS)


def diferentes(x, y, cols, sx='_a', sy='_b'):
    """máscara por coluna: valor diferente (nulo contra valor conta; float com folga relativa de 1e-12)."""
    out = {}
    for col in cols:
        u, v = c(col + sx), c(col + sy)
        dt = x.schema[col] if col in x.schema else None
        if dt is not None and dt.is_float():
            ig = (u.is_null() & v.is_null()) | (u.is_nan() & v.is_nan()).fill_null(False) | ((u - v).abs() <= 1e-12 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False)
        else:
            ig = u.eq_missing(v)
        out[col] = ~ig
    return out


J = A.join(B, on=K, how='full', suffix='_b', coalesce=True).rename({x: x + '_a' for x in COMUNS})
print('linhas só na r34:', J.filter(c('E_a').is_null() & c('E_b').is_not_null()).height if 'E_a' in J.columns else '-',
      '| só na e5ac2:', J.filter(c('company_id').is_not_null() & c('d_a').is_null()).height)
m = diferentes(A, J, COMUNS)
J = J.with_columns(**{'dif__' + k: v for k, v in m.items()})
dcols = ['dif__' + k for k in COMUNS]
J = J.with_columns(muda=pl.any_horizontal(dcols),
                   marca_ON=c('tesouraria_da_serie_das_emitidas_ON').fill_null(False), marca_PN=c('tesouraria_da_serie_das_emitidas_PN').fill_null(False))
J = J.with_columns(marcada=c('marca_ON') | c('marca_PN'))
VALOR = [x for x in COMUNS if x.startswith(('circ_', 'tes_ON', 'tes_PN', 'me_', 'q_', 'emitidas_', 'mktcap', 'estado_', 'causa_sem_valor', 'tesouraria_indeterminada'))]
J = J.with_columns(muda_valor=pl.any_horizontal(['dif__' + x for x in VALOR]))

print('\n### a) linhas que mudam (qualquer coluna comum)')
mu = J.filter(c('muda'))
print('linhas:', mu.height, '| companhias:', mu['company_id'].n_unique(), '|', mu.group_by('finalidade').len().rows())
print('mudam de valor (circ, tes, me, q, emitidas, estado, causa):', J.filter(c('muda_valor')).height)
print('por coluna:', sorted([(k, J[f'dif__{k}'].sum()) for k in COMUNS if J[f'dif__{k}'].sum() > 0], key=lambda t: -t[1]))
lin = []
for e in ESP:
    s = J.filter(c(f'marca_{e}') | (c(f'dif__circ_{e}') | c(f'dif__tes_{e}')))
    lin.append(s.select(*K, c('d_b').alias('d'), c('a_b').alias('a'), pl.lit(e).alias('especie'), c(f'marca_{e}').alias('marcada'),
        c(f'emitidas_{e}_a').alias('emitidas_antes'), c(f'emitidas_{e}_b').alias('emitidas_depois'), c(f'doc_{e}_b').alias('doc_emitidas'), c(f'ref_{e}_b').alias('ref_emitidas'),
        c(f'tes_{e}_a').alias('tes_antes'), c(f'tes_{e}_b').alias('tes_depois'), c(f'tes_doc_{e}_a').alias('tes_doc_antes'), c(f'tes_ref_{e}_a').alias('tes_ref_antes'),
        c(f'tes_doc_{e}_b').alias('tes_doc_novo'), c(f'tes_ref_{e}_b').alias('tes_ref_novo'), c(f'tes_pub_{e}_b').alias('tes_pub_novo'), c(f'tes_pub_versao_{e}_b').alias('tes_pub_versao_novo'),
        c(f'tesouraria_defasada_doc_{e}').alias('tesouraria_defasada_doc'), c(f'tesouraria_defasada_q_{e}').alias('tesouraria_defasada_q'),
        c(f'tesouraria_data_prova_{e}_a').alias('data_prova_antes'), c(f'tesouraria_data_prova_{e}_b').alias('data_prova'), c(f'tesouraria_prova_posterior_{e}_b').alias('prova_posterior'),
        c(f'circ_{e}_a').alias('circ_antes'), c(f'circ_{e}_b').alias('circ_depois'), c(f'me_{e}_a').alias('me_especie_antes'), c(f'me_{e}_b').alias('me_especie_depois'),
        c('me_documental_a').alias('me_documental_antes'), c('me_documental_b').alias('me_documental_depois'), c('muda'), c('muda_valor')))
L = pl.concat(lin).with_columns(erro_qtd_pct=(c('circ_antes') / c('circ_depois') - 1) * 100, erro_valor_pct=(c('me_documental_antes') / c('me_documental_depois') - 1) * 100,
                                erro_valor_especie_pct=(c('me_especie_antes') / c('me_especie_depois') - 1) * 100).sort(K + ['especie'])
L.write_csv(OUT + '/a_linhas_marcadas_ou_que_mudam.csv')
Lm = L.filter(c('marcada'))
print('linhas×espécie marcadas:', Lm.height, '| linhas:', Lm.select(K).n_unique(), '| companhias:', Lm['company_id'].n_unique(), '|', Lm.group_by('finalidade', 'especie').len().sort('finalidade', 'especie').rows())
print('erro em quantidade (circ antes / circ depois − 1), %:', Lm['erro_qtd_pct'].describe().rows())
print('erro em valor (me_documental), %:', Lm['erro_valor_pct'].describe().rows())

print('\n### b) linhas sem a marca que mudam (esperado 0)')
nm = J.filter(c('muda') & ~c('marcada'))
print('sem marca e mudam:', nm.height)
if nm.height:
    print(nm.select(*K, *[x for x in dcols if nm[x].any()]).head(20))
semv = L.filter(c('marcada') & (c('circ_antes').eq_missing(c('circ_depois'))) & c('me_documental_antes').eq_missing(c('me_documental_depois')))
semv = semv.with_columns(motivo=pl.when(c('circ_depois').is_null()).then(pl.lit('circulação NA antes e depois (outra causa deixa a linha sem valor)'))
                         .when(c('tes_antes').eq_missing(c('tes_depois'))).then(pl.lit('a tesouraria seguinte, levada a d, é igual à usada'))
                         .otherwise(pl.lit('outro')))
semv.write_csv(OUT + '/b_marcadas_sem_mudanca_de_valor.csv')
print('marcadas sem mudança de circulação nem de me_documental:', semv.height, semv.group_by('motivo').len().rows())
mv = L.filter(c('marcada') & ~(c('circ_antes').eq_missing(c('circ_depois'))) & c('me_documental_antes').eq_missing(c('me_documental_depois')))
print('marcadas que mudam a circulação mas não me_documental:', mv.height, mv.select('company_id', 'ano_mes', 'especie', 'me_documental_depois').head(10).rows())

print('\n### c) NA e estado inconsistente')
na = []
for col in ['me_documental'] + [f'circ_{e}' for e in ESP] + [f'me_{e}' for e in ESP]:
    na.append(J.filter(c(f'{col}_a').is_not_null() & c(f'{col}_b').is_null()).select(*K, pl.lit(col).alias('coluna'), pl.lit('vira_NA').alias('mudanca'), c(f'{col}_a').cast(pl.Float64).alias('antes'), c(f'{col}_b').cast(pl.Float64).alias('depois')))
    na.append(J.filter(c(f'{col}_a').is_null() & c(f'{col}_b').is_not_null()).select(*K, pl.lit(col).alias('coluna'), pl.lit('sai_de_NA').alias('mudanca'), c(f'{col}_a').cast(pl.Float64).alias('antes'), c(f'{col}_b').cast(pl.Float64).alias('depois')))
NA = pl.concat(na); NA.write_csv(OUT + '/c_na.csv')
print('viram NA ou saem de NA:', NA.group_by('coluna', 'mudanca').len().rows() or 'nenhuma')
inc = []
for e in ESP:
    for sx, rot in (('_a', 'r34'), ('_b', 'e5ac2')):
        x = J.select(*K, c(f'circ_{e}{sx}').alias('circ'), c(f'tes_{e}{sx}').alias('tes'), c(f'emitidas_{e}{sx}').alias('em'), c(f'tesouraria_para_leitura_{e}{sx}').alias('leit'),
                     c(f'tesouraria_data_prova_{e}{sx}').alias('dp'), c(f'tesouraria_prova_posterior_{e}{sx}').alias('pp'), c('a' + sx).alias('a'),
                     (c(f'marca_{e}') if sx == '_b' else pl.lit(False)).alias('marca'), (c(f'tesouraria_defasada_doc_{e}') if sx == '_b' else pl.lit(None, pl.Utf8)).alias('ddoc'),
                     c(f'tes_doc_{e}{sx}').alias('tdoc'))
        for nome, cond in (('circulacao_negativa', c('circ') < 0), ('tesouraria_acima_das_emitidas', c('tes') > c('em')), ('tesouraria_negativa', c('tes') < 0),
                           ('marca_sem_data_da_prova', c('marca') & c('dp').is_null()), ('marca_sem_documento_defasado', c('marca') & c('ddoc').is_null()),
                           ('marca_com_tesouraria_para_leitura', c('marca') & c('leit').is_not_null()), ('marca_e_documento_novo_igual_ao_defasado', c('marca') & (c('tdoc') == c('ddoc'))),
                           ('prova_posterior_incoerente_com_a', c('dp').is_not_null() & (c('pp') != (c('a') < c('dp'))))):
            n_ = x.filter(cond.fill_null(False))
            if n_.height:
                inc.append(n_.select(*K, pl.lit(e).alias('especie'), pl.lit(rot).alias('rodada'), pl.lit(nome).alias('teste')))
INC = pl.concat(inc) if inc else pl.DataFrame(schema={**{k: pl.Utf8 for k in K}, 'especie': pl.Utf8, 'rodada': pl.Utf8, 'teste': pl.Utf8})
INC.write_csv(OUT + '/c_estado_inconsistente.csv')
print('estado inconsistente (contagem por teste e rodada):', INC.group_by('teste', 'rodada').len().sort('teste', 'rodada').rows())
if INC.height:
    piv = INC.group_by('teste', 'especie', 'company_id', 'ano_mes', 'finalidade').agg(c('rodada').sort().str.join('+')).filter(c('rodada') != 'e5ac2+r34')
    print('inconsistências que só existem numa das rodadas:', piv.height); print(piv.head(20))

print('\n### l) data da prova e marca em todas as marcadas; me_documental igual nas não marcadas')
print('marcadas sem data da prova:', Lm.filter(c('data_prova').is_null()).height, '| sem prova_posterior:', Lm.filter(c('prova_posterior').is_null()).height,
      '| sem documento defasado:', Lm.filter(c('tesouraria_defasada_doc').is_null()).height)
print('linhas sem marca com me_documental diferente:', J.filter(~c('marcada') & c('dif__me_documental')).height, 'de', J.filter(~c('marcada')).height)
print('linhas sem marca com qualquer coluna diferente:', nm.height)

# --- documentos de tesouraria e emitidas (para e, f) ---
TE = pl.read_parquet(AC2 + '/dados/acoes_docs_tesouraria.parquet').select('company_id', 'especie', c('doc_id').cast(pl.Utf8), 'data_ref', 'data_pub', 'utilizavel_desde', 'tesouraria', 'tipo_doc')
EM = pl.read_parquet(AC2 + '/dados/acoes_docs_emitidas.parquet').select('company_id', 'especie', c('doc_id').cast(pl.Utf8), 'data_ref', 'data_pub', 'emitidas', 'tipo_doc')
DG = pl.read_csv(DIAG, infer_schema_length=0).with_columns(*[c(x).cast(pl.Float64) for x in ('q_linha', 'emitidas_proprias', 'tes_levada', 'delta', 'delta_pct', 'tes_seg_levada', 'razao', 'dias')])
print('\ndiagnóstico:', DG.height, 'linhas×espécie chamadas | motivos:', DG.group_by('motivo').len().sort('len', descending=True).rows())
Dm = DG.filter(c('motivo') == 'marcada').select('company_id', 'ano_mes', 'finalidade', 'especie')
chk = Lm.select('company_id', 'ano_mes', 'finalidade', 'especie').join(Dm, on=['company_id', 'ano_mes', 'finalidade', 'especie'], how='anti').height + \
      Dm.join(Lm.select('company_id', 'ano_mes', 'finalidade', 'especie'), on=['company_id', 'ano_mes', 'finalidade', 'especie'], how='anti').height
print('diagnóstico reproduz as marcas da e5ac2 (diferenças):', chk)

print('\n### e) data da prova, prova posterior e circulação contra a série antiga')
Ex = Lm.join(DG, on=['company_id', 'ano_mes', 'finalidade', 'especie'], how='left')
tsel = TE.group_by('company_id', 'especie', 'doc_id', 'data_ref').agg(c('utilizavel_desde').min(), c('data_pub').max())
Ex = Ex.with_columns(c('seg_ref').str.to_date(strict=False)).join(tsel, left_on=['company_id', 'especie', 'seg_doc', 'seg_ref'], right_on=['company_id', 'especie', 'doc_id', 'data_ref'], how='left')
Ex = Ex.with_columns(entrega_seguinte=pl.max_horizontal('utilizavel_desde', 'data_pub'),
                     circ_serie_antiga=c('emitidas_proprias') - c('tes_levada'))
Ex = Ex.with_columns(prova_igual_entrega=c('data_prova') == c('entrega_seguinte'),
                     dif_circ_pct=(c('circ_depois') / c('circ_serie_antiga') - 1) * 100)
Ex.write_csv(OUT + '/e_prova_e_circulacao.csv')
print('data da prova = entrega da posição seguinte:', Ex.group_by('prova_igual_entrega').len().rows())
print(Ex.filter(~c('prova_igual_entrega').fill_null(True) | c('prova_igual_entrega').is_null()).select('company_id', 'ano_mes', 'especie', 'seg_doc', 'entrega_seguinte', 'data_prova', 'data_prova_antes').head(20))
print('prova posterior a a:', Ex.filter(c('prova_posterior')).height, 'de', Ex.height, '| linhas:', Ex.filter(c('prova_posterior')).select(K).n_unique())
print('circulação nova contra emitidas próprias − tesouraria antiga (mesma base d), |dif| > 1%:', Ex.filter(c('dif_circ_pct').abs() > 1).height)
print(Ex.filter(c('dif_circ_pct').abs() > 1).select('company_id', 'ano_mes', 'especie', 'circ_depois', 'circ_serie_antiga', 'dif_circ_pct').head(30))
print('dif_circ_pct:', Ex['dif_circ_pct'].describe().rows())

print('\n### f) emitidas próprias do documento seguinte contra as emitidas da linha')
ev = pl.read_parquet(AC2 + '/dados/eventos_ledger.parquet').select('company_id', 'especie', 'data_ex', 'razao', 'label')
emsel = EM.group_by('company_id', 'especie', 'doc_id', 'data_ref').agg(c('emitidas').last().alias('emitidas_seguinte_cru'), c('tipo_doc').first().alias('tipo_doc_seguinte'))
F = Ex.join(emsel, left_on=['company_id', 'especie', 'seg_doc', 'seg_ref'], right_on=['company_id', 'especie', 'doc_id', 'data_ref'], how='left')
emdoc = EM.sort('data_ref').group_by('company_id', 'especie', 'doc_id').agg(c('emitidas').last().alias('em_doc_qualquer_ref'), c('data_ref').last().alias('ref_em_doc'), c('tipo_doc').first().alias('tipo_doc_qualquer'))
F = F.join(emdoc, left_on=['company_id', 'especie', 'seg_doc'], right_on=['company_id', 'especie', 'doc_id'], how='left').with_columns(
    juncao_emitidas_seguinte=pl.when(c('emitidas_seguinte_cru').is_not_null()).then(pl.lit('mesma_ref')).when(c('em_doc_qualquer_ref').is_not_null()).then(pl.lit('outra_ref_do_documento')).otherwise(pl.lit('documento_sem_emitidas')),
    emitidas_seguinte_cru=pl.coalesce('emitidas_seguinte_cru', 'em_doc_qualquer_ref'), tipo_doc_seguinte=pl.coalesce('tipo_doc_seguinte', 'tipo_doc_qualquer'))
tsg = TE.group_by('company_id', 'especie', 'doc_id').agg(c('tipo_doc').first().alias('tipo_doc_tes_seguinte'))
F = F.join(tsg, left_on=['company_id', 'especie', 'seg_doc'], right_on=['company_id', 'especie', 'doc_id'], how='left')
print('junção das emitidas do documento seguinte:', F.group_by('juncao_emitidas_seguinte', 'tipo_doc_tes_seguinte').len().rows())
evj = F.select('company_id', 'especie', 'ano_mes', 'finalidade', 'seg_ref', 'd').join(ev, on='company_id', how='inner').filter(
    (c('especie_right').is_null() | (c('especie_right') == c('especie'))) & (c('data_ex') > c('seg_ref')) & (c('data_ex') <= c('d').cast(pl.Date)))
evj = evj.group_by('company_id', 'especie', 'ano_mes', 'finalidade').agg(c('razao').product().alias('fator_eventos'), c('label').str.join(';').alias('eventos'))
F = F.join(evj, on=['company_id', 'especie', 'ano_mes', 'finalidade'], how='left').with_columns(c('fator_eventos').fill_null(1.0))
F = F.with_columns(emitidas_seguinte_levada=c('emitidas_seguinte_cru') * c('fator_eventos')).with_columns(
    dif_emitidas_pct=(c('emitidas_depois') / c('emitidas_seguinte_levada') - 1) * 100)
Ff = F.filter((c('dif_emitidas_pct').abs() > 1) | c('emitidas_seguinte_cru').is_null()).select(
    'company_id', 'especie', 'finalidade', 'ano_mes', 'd', 'doc_emitidas', 'emitidas_depois', 'seg_doc', 'seg_ref', 'tipo_doc_seguinte', 'emitidas_seguinte_cru', 'eventos', 'fator_eventos',
    'emitidas_seguinte_levada', 'dif_emitidas_pct', 'tes_seg_levada', 'tes_levada', 'delta', 'juncao_emitidas_seguinte', 'tipo_doc_tes_seguinte')
Ff.write_csv(OUT + '/f_emitidas_do_seguinte_diferentes.csv')
print('marcadas com emitidas do documento seguinte (levadas a d) diferentes mais de 1% das da linha:', Ff.filter(c('emitidas_seguinte_cru').is_not_null()).height,
      '| seguinte sem emitidas próprias:', Ff.filter(c('emitidas_seguinte_cru').is_null()).height)
print(Ff.select('company_id', 'especie', 'finalidade', 'ano_mes', 'emitidas_depois', 'seg_doc', 'tipo_doc_tes_seguinte', 'juncao_emitidas_seguinte', 'emitidas_seguinte_levada', 'dif_emitidas_pct', 'tes_levada', 'tes_seg_levada').head(40))

print('\n### g) continuidade da circulação antes e depois da janela marcada (mensais)')
M = J.filter(c('finalidade') == 'mensal')
cont = []
for e in ESP:
    mm = M.select('company_id', 'ano_mes', c(f'marca_{e}').alias('marca'), c(f'circ_{e}_a').alias('ca'), c(f'circ_{e}_b').alias('cb')).sort('company_id', 'ano_mes')
    mm = mm.with_columns(bloco=(c('marca') != c('marca').shift(1).over('company_id')).fill_null(True).cum_sum().over('company_id'))
    jan = mm.filter(c('marca')).group_by('company_id', 'bloco').agg(c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'), c('ano_mes').len().alias('meses'),
        c('ca').first().alias('a_ini'), c('ca').last().alias('a_fim'), c('cb').first().alias('b_ini'), c('cb').last().alias('b_fim'))
    ant = mm.select('company_id', c('ano_mes').alias('am_ant'), c('ca').alias('a_ant'), c('cb').alias('b_ant'))
    pos = mm.select('company_id', c('ano_mes').alias('am_pos'), c('ca').alias('a_pos'), c('cb').alias('b_pos'))
    jan = jan.join(ant, on='company_id').filter(c('am_ant') < c('ini')).group_by('company_id', 'bloco').agg(pl.all().sort_by('am_ant').last())
    jp = jan.select('company_id', 'bloco', 'fim').join(pos, on='company_id').filter(c('am_pos') > c('fim')).group_by('company_id', 'bloco').agg(pl.all().sort_by('am_pos').first()).drop('fim')
    jan = jan.join(jp, on=['company_id', 'bloco'], how='left').with_columns(pl.lit(e).alias('especie'))
    cont.append(jan)
G = pl.concat(cont, how='diagonal')
lg = lambda x, y: (x / y).log().abs()
G = G.with_columns(salto_antes_r34=lg(c('a_ini'), c('a_ant')) + lg(c('a_pos'), c('a_fim')).fill_null(0), salto_depois=lg(c('b_ini'), c('b_ant')) + lg(c('b_pos'), c('b_fim')).fill_null(0))
G = G.with_columns(piora=c('salto_depois') > c('salto_antes_r34') + 1e-9).sort('company_id', 'especie', 'ini')
G.write_csv(OUT + '/g_continuidade.csv')
print('janelas marcadas (mensais):', G.height, '| companhias:', G['company_id'].n_unique(), '| pioram:', G.filter(c('piora')).height)
print(G.filter(c('piora')).select('company_id', 'especie', 'ini', 'fim', 'am_ant', 'a_ant', 'a_ini', 'b_ini', 'am_pos', 'a_pos', 'a_fim', 'b_fim', 'salto_antes_r34', 'salto_depois'))

print('\n### d e j) cruzamento com a E5ab (p2_assinatura.csv)')
P2 = pl.read_csv(E5AB + '/p2_assinatura.csv', infer_schema_length=0).select('company_id', 'especie', 'finalidade', 'ano_mes', 'tipo', 'delta', 'doc_tes', 'ref_tes', 'doc_seg', 'ref_seg', 'pub_seg')
P2 = P2.rename({x: x + '_e5ab' for x in ('tipo', 'delta', 'doc_tes', 'ref_tes', 'doc_seg', 'ref_seg', 'pub_seg')})
KE = ['company_id', 'ano_mes', 'finalidade', 'especie']
# a _r34 já mudou a linha (contra a e5aa2, a base da E5ab)?
zz = []
for e in ESP:
    zz.append(Z.select(*K, pl.lit(e).alias('especie'), c(f'tes_doc_{e}').alias('tes_doc_e5aa2'), c(f'tes_{e}').alias('tes_e5aa2'), c(f'emitidas_{e}').alias('em_e5aa2'), c(f'doc_{e}').alias('doc_e5aa2'))
              .join(A.select(*K, c(f'tes_doc_{e}').alias('tes_doc_r34'), c(f'tes_{e}').alias('tes_r34'), c(f'emitidas_{e}').alias('em_r34'), c(f'doc_{e}').alias('doc_r34'),
                             c(f'tesouraria_para_leitura_{e}').alias('para_leitura_r34'), c(f'tes_ref_{e}').alias('tes_ref_r34')), on=K, how='full', coalesce=True))
ZZ = pl.concat(zz).with_columns(r34_mudou=~(c('tes_doc_e5aa2').eq_missing(c('tes_doc_r34')) & c('tes_e5aa2').eq_missing(c('tes_r34')) & c('em_e5aa2').eq_missing(c('em_r34')) & c('doc_e5aa2').eq_missing(c('doc_r34'))))
X = P2.join(Lm.select(*KE, pl.lit(True).alias('marcada_e5ac2')), on=KE, how='full', coalesce=True).with_columns(
    na_e5ab=c('tipo_e5ab').is_not_null(), marcada_e5ac2=c('marcada_e5ac2').fill_null(False))
X = X.join(DG.select(*KE, 'motivo', 'doc_tes', 'ref_tes', 'q_linha', 'emitidas_proprias', 'delta_pct', 'seg_doc', 'seg_ref', 'dias', 'razao'), on=KE, how='left') \
     .join(ZZ.select(*KE, 'r34_mudou', 'tes_doc_e5aa2', 'tes_doc_r34', 'tes_ref_r34', 'para_leitura_r34'), on=KE, how='left')
X = X.with_columns(motivo=pl.when(c('motivo').is_not_null()).then(c('motivo'))
                   .when(c('para_leitura_r34').is_not_null()).then(pl.lit('regra_nao_chamada: tesouraria para leitura'))
                   .otherwise(pl.lit('regra_nao_chamada: sem tesouraria ou sucessão')))
X = X.with_columns(situacao=pl.when(c('na_e5ab') & c('marcada_e5ac2')).then(pl.lit('nas_duas')).when(c('na_e5ab')).then(pl.lit('so_na_e5ab')).otherwise(pl.lit('so_na_e5ac2')))
p1 = pl.read_csv(E5AB + '/p1_delta_acima_1pct.csv', infer_schema_length=0).select('company_id', 'finalidade', 'ano_mes', 'especie', c('delta_pct').alias('delta_pct_e5ab_passo1'), c('n_eventos').alias('n_eventos_e5ab'))
X = X.join(p1, on=KE, how='left').sort('company_id', 'especie', 'ano_mes')
X.write_csv(OUT + '/d_j_cruzamento_e5ab.csv')
print('situação:', X.group_by('situacao').len().sort('situacao').rows())
print('só na E5ab, por motivo:', X.filter(c('situacao') == 'so_na_e5ab').group_by('motivo').len().sort('len', descending=True).rows())
print('só na E5ab com a _r34 já mudando a linha (contra a e5aa2):', X.filter((c('situacao') == 'so_na_e5ab') & c('r34_mudou')).height)
print(X.filter(c('situacao') == 'so_na_e5ab').select('company_id', 'especie', 'finalidade', 'ano_mes', 'motivo', 'r34_mudou', 'doc_tes_e5ab', 'doc_tes', 'seg_doc', 'dias', 'delta_pct', 'razao'))
so2 = X.filter(c('situacao') == 'so_na_e5ac2')
so2 = so2.with_columns(motivo_fora_da_e5ab=pl.when(c('r34_mudou')).then(pl.lit('a _r34 mudou a linha em relação à e5aa2 (base da E5ab)'))
                       .when(c('delta_pct_e5ab_passo1').is_null()).then(pl.lit('fora do passo 1 da E5ab (Delta da E5ab até 1%, ou linha não medida)'))
                       .otherwise(pl.lit('no passo 1 da E5ab, sem a assinatura dela (outra posição seguinte ou outra conta)')))
print('só na e5ac2:', so2.height, so2.group_by('motivo_fora_da_e5ab').len().rows())
print(so2.select('company_id', 'especie', 'finalidade', 'ano_mes', 'motivo_fora_da_e5ab', 'doc_tes', 'seg_doc', 'dias', 'delta_pct', 'delta_pct_e5ab_passo1', 'razao'))
so2.write_csv(OUT + '/d_so_na_e5ac2.csv')
jj = X.group_by('company_id').agg((c('na_e5ab')).sum().alias('e5ab'), c('marcada_e5ac2').sum().alias('e5ac2'), (c('situacao') == 'nas_duas').sum().alias('nas_duas'),
                                  (c('situacao') == 'so_na_e5ab').sum().alias('a_menos'), (c('situacao') == 'so_na_e5ac2').sum().alias('a_mais'),
                                  c('motivo').filter(c('situacao') != 'nas_duas').unique().sort().str.join('; ').alias('motivos')).sort('company_id')
jj.write_csv(OUT + '/j_por_companhia.csv')
print(jj)

print('\n### k) dezembro_formacao marcadas')
k_ = L.filter(c('marcada') & (c('finalidade') == 'dezembro_formacao'))
k_.write_csv(OUT + '/k_dezembro_formacao.csv')
print(k_.select('company_id', 'ano_mes', 'especie', 'circ_antes', 'circ_depois', 'tes_antes', 'tes_depois', 'tesouraria_defasada_doc', 'tes_doc_novo', 'data_prova', 'prova_posterior', 'erro_qtd_pct', 'erro_valor_pct'))

print('\n### i) diferenças entre a rodada 2dd36279 (e5ac) e a f0bd8150 (e5ac2)')
CM = [x for x in B1.columns if x in B.columns and x not in K]
I = B1.join(B, on=K, how='full', suffix='_b', coalesce=True).rename({x: x + '_a' for x in CM})
mi = diferentes(B1, I, CM)
I = I.with_columns(**{'dif__' + k: v for k, v in mi.items()}).with_columns(muda=pl.any_horizontal(['dif__' + k for k in CM]))
Ii = I.filter(c('muda'))
print('linhas diferentes:', Ii.height, '| companhias:', Ii['company_id'].n_unique(), '| colunas:', sorted([(k, I[f'dif__{k}'].sum()) for k in CM if I[f'dif__{k}'].sum() > 0], key=lambda t: -t[1]))
FL = pl.read_parquet(AC2 + '/dados/acoes_docs_fluxos.parquet').filter(~c('duplicata_de_bonificacao')).select('company_id', 'especie', 'data', 'delta', 'tipo_fluxo', c('doc_id').cast(pl.Utf8).alias('doc_fluxo'))
ii = []
for e in ESP:
    s = Ii.filter(c(f'tesouraria_da_serie_das_emitidas_{e}_a').fill_null(False) | c(f'tesouraria_da_serie_das_emitidas_{e}_b').fill_null(False) | c(f'dif__circ_{e}') | c(f'dif__tes_{e}'))
    s = s.select(*K, 'd_b', 'a_b', pl.lit(e).alias('especie'), c(f'tesouraria_da_serie_das_emitidas_{e}_a').alias('marca_2dd3'), c(f'tesouraria_da_serie_das_emitidas_{e}_b').alias('marca_f0bd'),
                 c(f'doc_{e}_b').alias('ancora'), c(f'tipo_doc_{e}_b').alias('tipo_ancora'), c(f'ref_{e}_b').alias('ref_ancora'), c(f'emitidas_{e}_b').alias('emitidas_linha'),
                 c(f'tes_doc_{e}_a').alias('tes_doc_2dd3'), c(f'tes_doc_{e}_b').alias('tes_doc_f0bd'), c(f'tes_{e}_a').alias('tes_2dd3'), c(f'tes_{e}_b').alias('tes_f0bd'),
                 c(f'circ_{e}_a').alias('circ_2dd3'), c(f'circ_{e}_b').alias('circ_f0bd'), c('me_documental_a').alias('me_2dd3'), c('me_documental_b').alias('me_f0bd'))
    ii.append(s)
II = pl.concat(ii)
fx = II.select(*K, 'especie', 'ref_ancora', 'd_b').join(FL, on=['company_id', 'especie'], how='inner').filter(
    ((c('data') > c('ref_ancora')) & (c('data') <= c('d_b').cast(pl.Date))) | ((c('data') <= c('ref_ancora')) & (c('data') > c('d_b').cast(pl.Date))))
fx = fx.group_by(*K, 'especie').agg(c('delta').sum().alias('fluxos_no_meio_soma'), pl.format('{}:{}:{}', c('data'), c('tipo_fluxo'), c('delta')).str.join(' | ').alias('fluxos_no_meio'))
II = II.join(fx, on=K + ['especie'], how='left').sort(K + ['especie'])
II.write_csv(OUT + '/i_diferencas_2dd3_f0bd.csv')
print('linhas×espécie com marca ou circulação diferente:', II.height, '| marca 2dd3 → f0bd:', II.group_by('marca_2dd3', 'marca_f0bd').len().rows(),
      '| âncora depois de d:', II.filter(c('ref_ancora') > c('d_b').cast(pl.Date)).height)
print(II.select('company_id', 'ano_mes', 'finalidade', 'especie', 'marca_2dd3', 'marca_f0bd', 'ancora', 'ref_ancora', 'd_b', 'fluxos_no_meio_soma', 'circ_2dd3', 'circ_f0bd').head(60))

DG2 = DG.with_columns(c('ref_anc').str.to_date(strict=False), c('d').str.to_date(strict=False))
print('A1: linhas×espécie em que a regra foi chamada com a âncora depois de d:', DG2.filter(c('ref_anc') > c('d')).height, '| por motivo:', DG2.filter(c('ref_anc') > c('d')).group_by('motivo').len().sort('len', descending=True).rows())
print('\n### h) casos pedidos, antes e depois, inteiros')
ALVO = [('BR_CVM_011312', 'ON', '2021-05', '2022-04'), ('BR_CVM_006173', 'PN', '2014-08', '2015-04')]
for cid in ('BR_CVM_006211', 'BR_CVM_022357'):
    ms = Lm.filter(c('company_id') == cid).select('ano_mes', 'especie')
    ms2 = P2.filter(c('company_id') == cid).select('ano_mes', 'especie')
    u = pl.concat([ms, ms2])
    if u.height:
        ALVO.append((cid, u['especie'][0], u['ano_mes'].min(), u['ano_mes'].max()))
print('alvos:', ALVO)
hh = []
for rot, x in (('r34', A), ('e5ac2_f0bd8150', B), ('e5ac_2dd36279', B1)):
    for cid, e, ini, fim in ALVO:
        hh.append(x.filter((c('company_id') == cid) & (c('ano_mes') >= ini) & (c('ano_mes') <= fim)).with_columns(pl.lit(rot).alias('rodada'), pl.lit(e).alias('especie_do_caso')))
H = pl.concat(hh, how='diagonal_relaxed').sort('company_id', 'ano_mes', 'finalidade', 'rodada')
H.select('rodada', 'especie_do_caso', *[x for x in H.columns if x not in ('rodada', 'especie_do_caso')]).write_csv(OUT + '/h_casos_inteiros.csv')
for cid, e, ini, fim in ALVO:
    print(H.filter((c('company_id') == cid) & (c('rodada') != 'e5ac_2dd36279')).select('ano_mes', 'finalidade', 'rodada', f'emitidas_{e}', f'tes_{e}', f'tes_doc_{e}', f'circ_{e}', 'me_documental',
          f'tesouraria_da_serie_das_emitidas_{e}', f'tesouraria_defasada_doc_{e}', f'tesouraria_data_prova_{e}'))
print('FIM')
