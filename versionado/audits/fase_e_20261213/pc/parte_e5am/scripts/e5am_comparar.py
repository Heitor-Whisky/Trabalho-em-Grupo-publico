"""E5am: prova do PR 140 (fc35b0d3) contra a _r44 (PR 137, acf944cf). Arquivos, capitalizacao_documental, tabelas por companhia, NA e tesouraria negativa,
e os itens da revisão (016101 de 12/2024 a 06/2025, 020362 e 024848 em 11/2026, colunas recon_* da 016101).
Uso: e5am_comparar.py <pacote_r44> <pacote_e5am> <saida>"""
import sys, os, hashlib, pathlib
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(150); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(40); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def igual(sa, col):
    u, v = c(col), c(col + '_b')
    if sa[col].is_float():
        return u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False)
    return u.eq_missing(v)


# 0. todos os arquivos do pacote: iguais, diferentes, só numa rodada
print('### 0. arquivos do pacote (fora logs e aberturas)')
arqs = []
for raiz, nome in ((PA, 'r44'), (PB, 'e5am')):
    for p in pathlib.Path(raiz).rglob('*'):
        rel = p.relative_to(raiz).as_posix()
        if p.is_file() and not rel.startswith(('logs/', 'aberturas/')):
            arqs.append((nome, rel, p))
rels = sorted({r for _n, r, _p in arqs})
ent = {(n, r): p for n, r, p in arqs}
linhas = []
for r in rels:
    a, b = ent.get(('r44', r)), ent.get(('e5am', r))
    st = 'so_r44' if b is None else 'so_e5am' if a is None else ('igual' if a.stat().st_size == b.stat().st_size and sha(a) == sha(b) else 'diferente')
    linhas.append({'arquivo': r, 'situacao': st})
ARQ = pl.DataFrame(linhas)
ARQ.write_csv(OUT + '/e5am_arquivos.csv')
print(ARQ['situacao'].value_counts().sort('situacao'))
print(ARQ.filter(c('situacao') != 'igual'))

# 1. capitalizacao_documental
K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('\n### 1. capitalizacao_documental: r44', A.shape, '| e5am', B.shape, '| chaves', A.select(K).n_unique(), B.select(K).n_unique())
NOVAS = sorted(set(B.columns) - set(A.columns)); print('colunas novas:', NOVAS, '| sumidas:', sorted(set(A.columns) - set(B.columns)))
for x in NOVAS:
    print('  ', x, B[x].value_counts().sort(x).to_dicts())
COM = [x for x in A.columns if x in B.columns and x not in K]
J = A.join(B, on=K, how='full', suffix='_b', coalesce=True)
print('linhas só numa das rodadas:', J.filter(c('d').is_null() | c('d_b').is_null()).height)
J = J.with_columns([(~igual(A.schema, col)).alias('dif__' + col) for col in COM])
cont = sorted([(col, J['dif__' + col].sum()) for col in COM if J['dif__' + col].sum() > 0], key=lambda t: -t[1])
print('colunas que mudam (linhas):'); [print(f'   {col}: {n}') for col, n in cont]
MUD = J.filter(pl.any_horizontal([c('dif__' + col) for col, _n in cont])) if cont else J.head(0)
MUD = MUD.with_columns(pl.concat_str([pl.when(c('dif__' + col)).then(pl.lit(col)) for col, _n in cont], separator=';', ignore_nulls=True).alias('colunas_que_mudam') if cont else pl.lit('').alias('colunas_que_mudam'))
print('linhas (company, ano_mes, finalidade) que mudam:', MUD.height)
print(MUD.group_by('company_id', 'colunas_que_mudam').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id'))
SEG = B.select('company_id', 'finalidade', c('ano_mes').alias('ano_mes_seg'), *[c(f'doc_{e}').cast(pl.Utf8).alias(f'doc_seg_{e}') for e in ('ON', 'PN')],
               *[c(f'tipo_doc_{e}').alias(f'tipo_seg_{e}') for e in ('ON', 'PN')], *[c(f'emitidas_{e}').alias(f'emit_seg_{e}') for e in ('ON', 'PN')]).sort('ano_mes_seg')
L = []
for r in MUD.iter_rows(named=True):
    for e in ('ON', 'PN'):
        cols_e = [x for x in r['colunas_que_mudam'].split(';') if x.endswith('_' + e)]
        geral = [x for x in r['colunas_que_mudam'].split(';') if not x.endswith(('_ON', '_PN'))]
        if not cols_e and not (geral and e == 'ON'):
            continue
        s = SEG.filter((c('company_id') == r['company_id']) & (c('finalidade') == r['finalidade']) & (c('ano_mes_seg') > r['ano_mes']) & (c(f'doc_seg_{e}') != (str(r[f'doc_{e}_b']) if r[f'doc_{e}_b'] is not None else ''))).head(1)
        L.append({'company_id': r['company_id'], 'ano_mes': r['ano_mes'], 'finalidade': r['finalidade'], 'especie': e, 'colunas': ';'.join(cols_e + (geral if e == 'ON' else [])),
                  'doc_antes': str(r[f'doc_{e}']), 'doc_depois': str(r[f'doc_{e}_b']), 'tipo_antes': r[f'tipo_doc_{e}'], 'tipo_depois': r[f'tipo_doc_{e}_b'],
                  'ref_antes': str(r[f'ref_efetiva_{e}']), 'ref_depois': str(r[f'ref_efetiva_{e}_b']),
                  'emitidas_antes': r[f'emitidas_{e}'], 'emitidas_depois': r[f'emitidas_{e}_b'], 'tes_antes': r[f'tes_{e}'], 'tes_depois': r[f'tes_{e}_b'],
                  'circ_antes': r[f'circ_{e}'], 'circ_depois': r[f'circ_{e}_b'], 'me_antes': r[f'me_{e}'], 'me_depois': r[f'me_{e}_b'],
                  'mktcap_serie_v2_antes': r['mktcap_serie_v2'], 'mktcap_serie_v2_depois': r['mktcap_serie_v2_b'],
                  'doc_seguinte': s[f'doc_seg_{e}'][0] if s.height else None, 'tipo_seguinte': s[f'tipo_seg_{e}'][0] if s.height else None,
                  'ano_mes_seguinte': s['ano_mes_seg'][0] if s.height else None, 'emitidas_seguinte': s[f'emit_seg_{e}'][0] if s.height else None})
X = pl.DataFrame(L, infer_schema_length=None) if L else pl.DataFrame()
if X.height:
    X.write_csv(OUT + '/e5am_linhas_que_mudam.csv')
    print(X.select('company_id', 'ano_mes', 'finalidade', 'especie', 'colunas', 'doc_antes', 'doc_depois', 'tipo_depois', 'emitidas_antes', 'emitidas_depois', 'tes_antes', 'tes_depois',
                   'mktcap_serie_v2_antes', 'mktcap_serie_v2_depois', 'doc_seguinte', 'ano_mes_seguinte', 'emitidas_seguinte').sort('company_id', 'finalidade', 'ano_mes', 'especie'))
# todas as colunas que mudam, linha a linha, em formato longo
LONGO = []
for col, _n in cont:
    s = J.filter(c('dif__' + col)).select(*K, pl.lit(col).alias('coluna'), c(col).cast(pl.Utf8).alias('antes'), c(col + '_b').cast(pl.Utf8).alias('depois'))
    LONGO.append(s)
if LONGO:
    pl.concat(LONGO).sort(*K, 'coluna').write_csv(OUT + '/e5am_celulas_que_mudam.csv')
for cia, de, ate in (('BR_CVM_016101', '2024-12', '2025-06'),):
    t = J.filter((c('company_id') == cia) & c('ano_mes').is_between(pl.lit(de), pl.lit(ate))).select(*K, c('doc_ON').cast(pl.Utf8), c('doc_ON_b').cast(pl.Utf8), 'tipo_doc_ON_b', 'ref_efetiva_ON_b',
        'emitidas_ON', 'emitidas_ON_b', 'tes_ON_b', 'me_ON', 'me_ON_b', *[x + '_b' for x in ('evidencia_exclusao_ON', 'anchor_afetada_por_exclusao_ON') if x in COM]).sort('finalidade', 'ano_mes')
    print('\n###', cia); print(t); t.write_csv(OUT + f'/e5am_{cia[-6:]}.csv')

# 3 e 4. tabelas da camada e das etapas
CHAVES = {'acoes_diarias': ['company_id', 'especie', 'data'], 'conferencia_ancoras': ['company_id', 'especie', 'data', 'fonte'],
          'classes_pn': ['company_id', 'data', 'classe'], 'base_diaria': ['data', 'company_id', 'ticker', 'isin', 'source_line'], 'mktcap_mensal': ['company_id', 'ano_mes']}
QTD_BASE = ['emitidas', 'tesouraria', 'acoes_circulacao_classe', 'mktcap_classe', 'marca_acoes', 'marca_tesouraria']
CAND = [['company_id', 'especie', 'data'], ['company_id', 'ano_mes', 'finalidade'], ['company_id', 'ano_mes', 'especie'], ['company_id', 'ano_mes'], ['company_id', 'data', 'classe'],
        ['company_id', 'especie', 'data_ref', 'doc_id'], ['company_id', 'doc_id', 'especie'], ['company_id', 'evento_id']]
RES = []
for rel in ARQ.filter((c('situacao') == 'diferente') & c('arquivo').str.ends_with('.parquet'))['arquivo']:
    nome = pathlib.Path(rel).stem
    a = pl.read_parquet(f'{PA}/{rel}'); b = pl.read_parquet(f'{PB}/{rel}')
    if nome == 'base_diaria':
        a = a.select(*CHAVES[nome], *QTD_BASE); b = b.select(*CHAVES[nome], *QTD_BASE)
    print(f'\n### {rel}: r44 {a.shape} | e5am {b.shape} | colunas novas {sorted(set(b.columns) - set(a.columns))} | sumidas {sorted(set(a.columns) - set(b.columns))}')
    comuns = [x for x in a.columns if x in b.columns]
    sa = a.select(comuns).join(b.select(comuns), on=comuns, how='anti', nulls_equal=True)
    sb = b.select(comuns).join(a.select(comuns), on=comuns, how='anti', nulls_equal=True)
    print('linhas só na r44:', sa.height, '| só na e5am:', sb.height)
    if 'company_id' in comuns:
        pc = pl.concat([sa.group_by('company_id').agg(pl.len().alias('so_r44')), sb.group_by('company_id').agg(pl.len().alias('so_e5am'))], how='diagonal').group_by('company_id').agg(c('so_r44').sum(), c('so_e5am').sum()).sort('company_id')
        print(pc)
        for r in pc.iter_rows(named=True):
            RES.append({'tabela': rel, 'company_id': r['company_id'], 'linhas_so_r44': r['so_r44'], 'linhas_so_e5am': r['so_e5am']})
    if sb.height + sa.height == 0 and set(a.columns) == set(b.columns):
        print('(mesmo conteúdo, ordem ou bytes diferentes)')
    k = CHAVES.get(nome) or next((k for k in CAND if all(x in comuns for x in k) and a.select(k).n_unique() == a.height and b.select(k).n_unique() == b.height), None)
    if k and sa.height + sb.height:
        val = [x for x in comuns if x not in k]
        jj = sa.join(sb, on=k, how='full', suffix='_b', coalesce=True)
        print('chave', k, '| linhas com a chave só na r44:', jj.filter(pl.all_horizontal([c(x + '_b').is_null() for x in val]) if val else pl.lit(False)).height)
        dif = {x: jj.filter(~igual(a.schema, x)).height for x in val}
        print('colunas que mudam:', {x: n for x, n in dif.items() if n})
        mostrar = jj.filter(pl.any_horizontal([~igual(a.schema, x) for x in val])).sort(k)
        mostrar.write_csv(f'{OUT}/e5am_dif_{nome}.csv')
        if nome in ('acoes_diarias', 'classes_pn', 'conferencia_ancoras', 'eventos_inferidos'):
            print(mostrar.head(60))
    elif sa.height + sb.height:
        pl.concat([sa.with_columns(pl.lit('so_r44').alias('lado')), sb.with_columns(pl.lit('so_e5am').alias('lado'))], how='diagonal_relaxed').write_csv(f'{OUT}/e5am_dif_{nome}.csv')
        print(pl.concat([sa.with_columns(pl.lit('so_r44').alias('lado')), sb.with_columns(pl.lit('so_e5am').alias('lado'))], how='diagonal_relaxed').head(40))
if RES:
    pl.DataFrame(RES).write_csv(OUT + '/e5am_tabelas_por_companhia.csv')

# 5. NA e tesouraria negativa
print('\n### 5. NA e tesouraria negativa (capitalizacao_documental)')
conf = []
for e in ('ON', 'PN'):
    for nome, cond in ((f'vira NA ({e})', (c(f'emitidas_{e}').is_not_null() & c(f'emitidas_{e}_b').is_null()) | (c(f'circ_{e}').is_not_null() & c(f'circ_{e}_b').is_null()) | (c(f'me_{e}').is_not_null() & c(f'me_{e}_b').is_null())),
                       (f'sai de NA ({e})', (c(f'emitidas_{e}').is_null() & c(f'emitidas_{e}_b').is_not_null()) | (c(f'circ_{e}').is_null() & c(f'circ_{e}_b').is_not_null()) | (c(f'me_{e}').is_null() & c(f'me_{e}_b').is_not_null())),
                       (f'tesouraria negativa ({e})', c(f'tes_{e}_b') < 0)):
        s = J.filter(cond.fill_null(False)).select(*K, pl.lit(nome).alias('conferencia'), c(f'estado_{e}_b').alias('estado'))
        conf.append(s); print(nome, s.height)
for nome, cond in (('me_documental vira NA', c('me_documental').is_not_null() & c('me_documental_b').is_null()), ('me_documental sai de NA', c('me_documental').is_null() & c('me_documental_b').is_not_null())):
    if 'me_documental' in COM:
        s = J.filter(cond.fill_null(False)).select(*K, pl.lit(nome).alias('conferencia'), pl.lit(None).alias('estado')); conf.append(s); print(nome, s.height)
ad1 = pl.read_parquet(PB + '/camada_dados/dados/acoes_diarias.parquet')
print('camada: tesouraria negativa', ad1.filter(c('tesouraria') < 0).height, '| circulacao negativa', ad1.filter(c('circulacao') < 0).height)
pl.concat(conf, how='vertical_relaxed').write_csv(OUT + '/e5am_conferencias.csv')

# itens da revisão
print('\n### revisão: 016101 de 12/2024 a 06/2025 (r44 -> e5am)')
V = ['doc_ON', 'tipo_doc_ON', 'emitidas_ON', 'tes_ON', 'circ_ON', 'me_ON', 'p_ON', 'mktcap_serie_v2', 'leitura_descartada_prova_posterior', 'leitura_descartada_data_prova', 'evidencia_exclusao_ON', 'anchor_afetada_por_exclusao_ON', 'emitidas_PN', 'estado_ON']
t = J.filter((c('company_id') == 'BR_CVM_016101') & c('ano_mes').is_between(pl.lit('2024-12'), pl.lit('2025-06'))).sort('finalidade', 'ano_mes')
print(t.select(*K, *[x for v in V for x in (v, v + '_b')]))
t.select(*K, *[x for v in V for x in (v, v + '_b')]).write_csv(OUT + '/e5am_016101_revisao.csv')
RC = [x for x in COM if x.startswith('recon_')]
rr = J.filter((c('company_id') == 'BR_CVM_016101') & c('ano_mes').is_between(pl.lit('2024-12'), pl.lit('2025-06')))
print('colunas recon_* que mudam na 016101 (12/2024 a 06/2025):', {x: rr.filter(c('dif__' + x)).select(pl.concat_str('ano_mes', 'finalidade', separator='/')).to_series().to_list() for x in RC if rr['dif__' + x].sum()})
print('016101, linhas PN que existem só na e5am (emitidas_PN nula na r44 e não nula na e5am):', J.filter((c('company_id') == 'BR_CVM_016101') & c('emitidas_PN').is_null() & c('emitidas_PN_b').is_not_null()).height)
print('\n### revisão: 020362 e 024848 em 11/2026')
print(J.filter(c('company_id').is_in(['BR_CVM_020362', 'BR_CVM_024848']) & (c('ano_mes') >= '2026-09')).select(*K, 'emitidas_ON', 'emitidas_ON_b', 'tes_ON', 'tes_ON_b', 'circ_ON', 'circ_ON_b', 'me_ON', 'me_ON_b',
      *[x for v in ('tesouraria_sem_o_cancelado_ON', 'tesouraria_cancelamento_doc_ON', 'tesouraria_antes_do_cancelamento_ON', 'tesouraria_queda_sem_ato_ON') for x in (v, v + '_b')]).sort('company_id', 'finalidade', 'ano_mes'))
print('\n### revisão: companhias com alguma mudança em capitalizacao_documental:', sorted(MUD['company_id'].unique().to_list()))
