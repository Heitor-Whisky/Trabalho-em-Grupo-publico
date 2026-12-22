"""E5ak: prova do PR 139 (c0c5c9ee) contra a E5ai. Itens 1 a 5 do pedido.
Uso: e5ak_comparar.py <pacote_e5ai> <pacote_e5ak> <e5ai_linhas_que_mudam.csv da E5ai> <saida>"""
import sys, os, hashlib, pathlib
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(150); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(40); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, E5AI, OUT = sys.argv[1:5]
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
for raiz, nome in ((PA, 'e5ai'), (PB, 'e5ak')):
    for p in pathlib.Path(raiz).rglob('*'):
        rel = p.relative_to(raiz).as_posix()
        if p.is_file() and not rel.startswith(('logs/', 'aberturas/')):
            arqs.append((nome, rel, p))
rels = sorted({r for _n, r, _p in arqs})
ent = {(n, r): p for n, r, p in arqs}
linhas = []
for r in rels:
    a, b = ent.get(('e5ai', r)), ent.get(('e5ak', r))
    st = 'so_e5ai' if b is None else 'so_e5ak' if a is None else ('igual' if a.stat().st_size == b.stat().st_size and sha(a) == sha(b) else 'diferente')
    linhas.append({'arquivo': r, 'situacao': st})
ARQ = pl.DataFrame(linhas)
ARQ.write_csv(OUT + '/e5ak_arquivos.csv')
print(ARQ['situacao'].value_counts().sort('situacao'))
print(ARQ.filter(c('situacao') != 'igual'))

# 1. capitalizacao_documental
K = ['company_id', 'ano_mes', 'finalidade']
A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('\n### 1. capitalizacao_documental: e5ai', A.shape, '| e5ak', B.shape, '| chaves', A.select(K).n_unique(), B.select(K).n_unique())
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
    X.write_csv(OUT + '/e5ak_linhas_que_mudam.csv')
    print(X.select('company_id', 'ano_mes', 'finalidade', 'especie', 'colunas', 'doc_antes', 'doc_depois', 'tipo_depois', 'emitidas_antes', 'emitidas_depois', 'tes_antes', 'tes_depois',
                   'mktcap_serie_v2_antes', 'mktcap_serie_v2_depois', 'doc_seguinte', 'ano_mes_seguinte', 'emitidas_seguinte').sort('company_id', 'finalidade', 'ano_mes', 'especie'))
# todas as colunas que mudam, linha a linha, em formato longo
LONGO = []
for col, _n in cont:
    s = J.filter(c('dif__' + col)).select(*K, pl.lit(col).alias('coluna'), c(col).cast(pl.Utf8).alias('antes'), c(col + '_b').cast(pl.Utf8).alias('depois'))
    LONGO.append(s)
if LONGO:
    pl.concat(LONGO).sort(*K, 'coluna').write_csv(OUT + '/e5ak_celulas_que_mudam.csv')
for cia, de, ate in (('BR_CVM_016101', '2025-02', '2025-08'),):
    t = J.filter((c('company_id') == cia) & c('ano_mes').is_between(pl.lit(de), pl.lit(ate))).select(*K, c('doc_ON').cast(pl.Utf8), c('doc_ON_b').cast(pl.Utf8), 'tipo_doc_ON_b', 'ref_efetiva_ON_b',
        'emitidas_ON', 'emitidas_ON_b', 'tes_ON_b', 'me_ON', 'me_ON_b', *[x + '_b' for x in ('evidencia_exclusao_ON', 'anchor_afetada_por_exclusao_ON') if x in COM]).sort('finalidade', 'ano_mes')
    print('\n###', cia); print(t); t.write_csv(OUT + f'/e5ak_{cia[-6:]}.csv')

# 2. n_eventos_repetidos_tes_*
print('\n### 2. n_eventos_repetidos_tes_* > 0')
TCOL = [x for x in B.columns if x.startswith('n_eventos_repetidos_tes_')]
R = B.filter(pl.any_horizontal([c(x).fill_null(0) > 0 for x in TCOL])) if TCOL else B.head(0)
R = R.select(*K, *TCOL, *[c(f'doc_tes_{e}').cast(pl.Utf8) if f'doc_tes_{e}' in B.columns else pl.lit(None).alias(f'doc_tes_{e}') for e in ('ON', 'PN')], 'tes_ON', 'tes_PN', 'emitidas_PN', 'n_eventos_repetidos_PN')
A18 = pl.read_csv(E5AI, infer_schema_length=0).filter(c('causa') == 'sem_causa_conhecida', c('especie') == 'PN').select('company_id', 'ano_mes', 'finalidade').with_columns(pl.lit(True).alias('nas_18_da_e5ai'))
R = R.join(A18, on=K, how='left').with_columns(c('nas_18_da_e5ai').fill_null(False))
print('linhas:', R.height, '| das 18 da E5ai sem a marca:', A18.join(R.select(K), on=K, how='anti').height)
print(A18.join(R.select(K), on=K, how='anti'))
print(R.sort('company_id', 'finalidade', 'ano_mes')); R.write_csv(OUT + '/e5ak_tes_repetidos.csv')
print('014320 2010-09:'); print(B.filter((c('company_id') == 'BR_CVM_014320') & (c('ano_mes') == '2010-09')).select(*K, *TCOL, 'n_eventos_repetidos_PN', 'emitidas_PN', 'tes_PN'))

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
    print(f'\n### {rel}: e5ai {a.shape} | e5ak {b.shape} | colunas novas {sorted(set(b.columns) - set(a.columns))} | sumidas {sorted(set(a.columns) - set(b.columns))}')
    comuns = [x for x in a.columns if x in b.columns]
    sa = a.select(comuns).join(b.select(comuns), on=comuns, how='anti', nulls_equal=True)
    sb = b.select(comuns).join(a.select(comuns), on=comuns, how='anti', nulls_equal=True)
    print('linhas só na e5ai:', sa.height, '| só na e5ak:', sb.height)
    if 'company_id' in comuns:
        pc = pl.concat([sa.group_by('company_id').agg(pl.len().alias('so_e5ai')), sb.group_by('company_id').agg(pl.len().alias('so_e5ak'))], how='diagonal').group_by('company_id').agg(c('so_e5ai').sum(), c('so_e5ak').sum()).sort('company_id')
        print(pc)
        for r in pc.iter_rows(named=True):
            RES.append({'tabela': rel, 'company_id': r['company_id'], 'linhas_so_e5ai': r['so_e5ai'], 'linhas_so_e5ak': r['so_e5ak']})
    if sb.height + sa.height == 0 and set(a.columns) == set(b.columns):
        print('(mesmo conteúdo, ordem ou bytes diferentes)')
    k = CHAVES.get(nome) or next((k for k in CAND if all(x in comuns for x in k) and a.select(k).n_unique() == a.height and b.select(k).n_unique() == b.height), None)
    if k and sa.height + sb.height:
        val = [x for x in comuns if x not in k]
        jj = sa.join(sb, on=k, how='full', suffix='_b', coalesce=True)
        print('chave', k, '| linhas com a chave só na e5ai:', jj.filter(pl.all_horizontal([c(x + '_b').is_null() for x in val]) if val else pl.lit(False)).height)
        dif = {x: jj.filter(~igual(a.schema, x)).height for x in val}
        print('colunas que mudam:', {x: n for x, n in dif.items() if n})
        mostrar = jj.filter(pl.any_horizontal([~igual(a.schema, x) for x in val])).sort(k)
        mostrar.write_csv(f'{OUT}/e5ak_dif_{nome}.csv')
        if nome in ('acoes_diarias', 'classes_pn', 'conferencia_ancoras', 'eventos_inferidos'):
            print(mostrar.head(60))
    elif sa.height + sb.height:
        pl.concat([sa.with_columns(pl.lit('so_e5ai').alias('lado')), sb.with_columns(pl.lit('so_e5ak').alias('lado'))], how='diagonal_relaxed').write_csv(f'{OUT}/e5ak_dif_{nome}.csv')
        print(pl.concat([sa.with_columns(pl.lit('so_e5ai').alias('lado')), sb.with_columns(pl.lit('so_e5ak').alias('lado'))], how='diagonal_relaxed').head(40))
if RES:
    pl.DataFrame(RES).write_csv(OUT + '/e5ak_tabelas_por_companhia.csv')

# 011592 PN na camada
print('\n### 011592 PN, acoes_diarias, mudanças agrupadas por valor')
ad = [pl.read_parquet(f'{p}/camada_dados/dados/acoes_diarias.parquet').filter((c('company_id') == 'BR_CVM_011592') & (c('especie') == 'PN')) for p in (PA, PB)]
jj = ad[0].join(ad[1], on=['company_id', 'especie', 'data'], how='full', suffix='_b', coalesce=True).filter(~c('emitidas').eq_missing(c('emitidas_b')) | ~c('tesouraria').eq_missing(c('tesouraria_b')))
print(jj.group_by('emitidas', 'emitidas_b', 'tesouraria', 'tesouraria_b').agg(c('data').min().alias('de'), c('data').max().alias('ate'), pl.len().alias('dias')).sort('de'))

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
pl.concat(conf, how='vertical_relaxed').write_csv(OUT + '/e5ak_conferencias.csv')
