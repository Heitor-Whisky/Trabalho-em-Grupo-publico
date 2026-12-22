"""E5aq: prova do PR 143 (4965ebc2, PRECO_COM_EVENTO_DA_CLASSE_PN, só no e04) contra a _e5ap. Só leitura.
1) capitalizacao_documental: linhas e colunas que mudam, preço, evento usado e a classe em que está, me_documental, série; mês anterior e seguinte;
2) varredura: linhas de precos_classe com evento da mesma espécie entre data_negocio (exclusive) e d (inclusive) que continuam sem ajuste depois da regra, com motivo;
3) alertas (limite 2,0) contra a _e5ap e a _e5am.
A regra (eventos_do_preco do e04 em 4965ebc2) é repetida aqui, sem importar o e04, com DIAS_MESMO_ATO = 10 e FOLGA_MESMO_ATO = 0,01 (motor_quantidades) e DIAS_PRECO = 90.
Uso: e5aq_comparar.py <pacote_e5am> <pacote_e5ap> <pacote_e5aq> <eventos_sem_quantidade.csv> <saida>"""
import sys, os, math
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(300); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_str_lengths(60); pl.Config.set_fmt_float("full")
c = pl.col
PM, PA, PB, ESQ, OUT = sys.argv[1:6]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
LIM = 2.0
DIAS, FOLGA = 10, 0.01
LETRAS = ('PNA', 'PNB', 'PNC', 'PND')
CD = '/dados/capitalizacao_documental.parquet'
M, A, B = (pl.read_parquet(p + CD) for p in (PM, PA, PB))


DIAS_PRECO = 90


def eventos_do_preco(evd, negocios):
    perto = lambda a, b: abs((a - b).days) <= DIAS
    igual = lambda a, b: abs(a / b - 1) <= FOLGA
    out, conflitos = dict(evd), []
    for cid, cl in sorted(negocios):
        ficam = [x for x in evd.get((cid, cl), []) if x[1]]
        cand = sorted((dx, rz, k) for k in (LETRAS if cl == 'PN' else ('PN',) if cl in LETRAS else ()) for dx, rz in evd.get((cid, k), [])
                      if rz and not (cl == 'PN' and any(abs((n - dx).days) <= DIAS_PRECO for n in negocios.get((cid, k), ()))))
        for dx, rz, k in cand:
            if any(perto(dx, d2) and igual(rz, r2) for d2, r2 in ficam):
                continue
            if any(k2 != k and perto(dx, d2) and not igual(rz, r2) for d2, r2, k2 in cand):
                conflitos.append((cid, cl, k, dx, rz))
            else:
                ficam.append((dx, rz))
        if ficam:
            out[(cid, cl)] = sorted(ficam)
    return out, conflitos


# eventos como o e04 os lê
comp = pl.read_parquet(PB + '/dados/eventos_composicao.parquet')
esq = pl.read_csv(ESQ, infer_schema_length=0).select('company_id', 'classe', c('data_ex').str.to_date())
comp = comp.join(esq, on=['company_id', 'classe', 'data_ex'], how='anti', maintain_order='left')
evd = {}
for r in comp.select('company_id', 'classe', 'data_ex', 'razao_composta').sort('company_id', 'classe', 'data_ex').iter_rows(named=True):
    evd.setdefault((r['company_id'], r['classe']), []).append((r['data_ex'], r['razao_composta']))
px = pl.read_parquet(PB + '/dados/precos_classe.parquet')
print('precos_classe:', px.height, '| igual na _e5ap:', px.sort(pl.all()).equals(pl.read_parquet(PA + '/dados/precos_classe.parquet').sort(pl.all())))
neg = set(px.select('company_id', 'classe').unique().iter_rows())
negocios = {}
for c_, k_, n_ in px.filter(c('data_negocio').is_not_null()).select('company_id', 'classe', 'data_negocio').unique().iter_rows():
    negocios.setdefault((c_, k_), []).append(n_)
evn, conflitos = eventos_do_preco(evd, negocios)
print('conflitos (letras com razões diferentes a até 10 dias), recalculados aqui:', len(conflitos)); [print('  ', x) for x in conflitos]
bd = pl.read_parquet(PB + '/camada_dados/dados/base_diaria.parquet', columns=['data', 'company_id', 'ticker', 'fechamento'])


def fator(ev, r):
    f, usados = 1.0, []
    for dx, rz in ev.get((r['company_id'], r['classe']), []):
        if r['data_negocio'] is not None and r['d'] is not None and r['data_negocio'] < dx <= r['d'] and rz:
            f *= rz; usados.append((dx, rz))
    return f, usados


def origem(cid, cl, dx, rz):
    return [k for (c2, k), lst in evd.items() if c2 == cid and any(d2 == dx and abs(rz / r2 - 1) <= 1e-9 for d2, r2 in lst if r2)]


lin = []
for r in px.iter_rows(named=True):
    f0, _ = fator(evd, r); f1, us = fator(evn, r)
    lin.append({'company_id': r['company_id'], 'ano_mes': r['ano_mes'], 'classe': r['classe'], 'ticker': r['ticker'], 'd': r['d'], 'data_negocio': r['data_negocio'], 'fechamento': r['fechamento'],
                'fator_antes': f0, 'fator_depois': f1, 'eventos_usados': ' '.join(f'{dx}x{rz:.6g}[{"/".join(origem(r["company_id"], r["classe"], dx, rz))}]' for dx, rz in us)})
PX = pl.DataFrame(lin)
mud = PX.filter(c('fator_antes') != c('fator_depois'))
prim = []
for r in mud.iter_rows(named=True):
    dx = min(__import__('datetime').date.fromisoformat(u.split('x')[0]) for u in r['eventos_usados'].split(' ')) if r['eventos_usados'] else None
    q = bd.filter(c('company_id') == r['company_id'], c('ticker') == r['ticker'], c('data') >= dx).sort('data').head(1) if dx else bd.head(0)
    prim.append((q['data'][0], q['fechamento'][0]) if q.height else (None, None))
mud = mud.with_columns((c('fechamento') / c('fator_antes')).alias('preco_antes'), (c('fechamento') / c('fator_depois')).alias('preco_depois'),
                       pl.Series('primeiro_negocio_depois_da_ex', [x[0] for x in prim], dtype=pl.Date), pl.Series('primeiro_preco_depois_da_ex', [x[1] for x in prim], dtype=pl.Float64))
print('\n### 1. preços que a regra nova muda (precos_classe):', mud.height); print(mud)

# 1. capitalizacao_documental
print('\n### 1. capitalizacao_documental: _e5aq contra _e5ap')
print('linhas:', A.height, B.height, '| colunas iguais:', A.columns == B.columns)
j = A.join(B, on=K, how='full', coalesce=True, suffix='_q', validate='1:1')
dif = {}
for col in [x for x in A.columns if x not in K]:
    n = j.select((~c(col).eq_missing(c(col + '_q'))).sum()).item()
    if n:
        dif[col] = n
print('colunas com célula diferente:', dif)
ch = j.filter(pl.any_horizontal(~c(col).eq_missing(c(col + '_q')) for col in dif))
print('linhas que mudam:', ch.height)
pcols = [x for x in A.columns if x.startswith('p_')]
for r in ch.sort(K).iter_rows(named=True):
    print(f"\n-- {r['company_id']} {r['ano_mes']} {r['finalidade']}")
    for col in dif:
        if r[col] != r[col + '_q']:
            print(f'   {col}: {r[col]} -> {r[col + "_q"]}')
    for x in mud.filter(c('company_id') == r['company_id'], c('ano_mes') == r['ano_mes']).iter_rows(named=True):
        print(f"   preço da classe {x['classe']} ({x['ticker']}): último negócio {x['data_negocio']}, d {x['d']}, preço {x['preco_antes']} -> {x['preco_depois']}, eventos usados (data x razão [classe do registro]) {x['eventos_usados']}, primeiro negócio depois da ex {x['primeiro_negocio_depois_da_ex']} a {x['primeiro_preco_depois_da_ex']}")
    viz = j.filter(c('company_id') == r['company_id'], c('finalidade') == 'mensal').sort('ano_mes').select('ano_mes', 'me_documental', 'me_documental_q', 'mktcap_serie_v2_q')
    i = viz['ano_mes'].to_list().index(r['ano_mes']) if r['ano_mes'] in viz['ano_mes'].to_list() else None
    if i is not None:
        print(viz.slice(max(i - 1, 0), 3))
        a0 = viz['me_documental_q'][i - 1] if i > 0 else None
        a2 = viz['me_documental_q'][i + 1] if i + 1 < viz.height else None
        if a0 and a2 and r['me_documental'] and r['me_documental_q']:
            g = math.sqrt(a0 * a2)
            print(f"   |ln(me/média geométrica dos vizinhos)|: antes {abs(math.log(r['me_documental'] / g)):.4f} -> depois {abs(math.log(r['me_documental_q'] / g)):.4f}",
                  '| melhora' if abs(math.log(r['me_documental_q'] / g)) < abs(math.log(r['me_documental'] / g)) else '| não melhora')
        s = r['mktcap_serie_v2_q']
        if s and r['me_documental'] and r['me_documental_q']:
            print(f"   série/me: antes {s / r['me_documental']} -> depois {s / r['me_documental_q']}")
ch.select(*K, *[x for col in dif for x in (col, col + '_q')]).write_csv(OUT + '/e5aq_linhas_que_mudam.csv')
mud.write_csv(OUT + '/e5aq_precos_que_mudam.csv')

# 2. varredura
print('\n### 2. varredura: evento da mesma espécie entre data_negocio (exclusive) e d (inclusive), preço ainda sem esse evento')
esp = lambda k: 'ON' if k == 'ON' else 'UNT' if k == 'UNT' else 'PN'
evc = comp.filter(c('razao_composta').is_not_null(), c('razao_composta') != 1.0).select('company_id', c('classe').alias('classe_ev'), 'data_ex', 'razao_composta')
x = PX.filter(c('data_negocio').is_not_null(), c('d').is_not_null(), c('data_negocio') < c('d')).join(evc, on='company_id', how='inner').filter(
    (c('data_ex') > c('data_negocio')) & (c('data_ex') <= c('d')))
x = x.with_columns(pl.col('classe').map_elements(esp, return_dtype=pl.Utf8).alias('esp'), pl.col('classe_ev').map_elements(esp, return_dtype=pl.Utf8).alias('esp_ev'))
x = x.filter((c('esp') == c('esp_ev')) | (c('esp') == 'UNT') | (c('esp_ev') == 'UNT'))
print('classes nos eventos:', comp['classe'].value_counts().sort('classe').rows(), '| classes nos preços:', px['classe'].value_counts().sort('classe').rows())
print('pares (linha de preço, evento) com evento da mesma espécie, ou da unit, no intervalo:', x.height, '| linhas de preço:', x.select('company_id', 'ano_mes', 'classe').unique().height,
      '| por classe do preço e do evento:', x.group_by('classe', 'classe_ev').len().sort('classe', 'classe_ev').rows())
rows, nao_cobertos = [], []
for r in x.iter_rows(named=True):
    proprios = evn.get((r['company_id'], r['classe']), [])
    coberto = any(abs((r['data_ex'] - d2).days) <= DIAS and r2 and abs(r['razao_composta'] / r2 - 1) <= FOLGA for d2, r2 in proprios if r['data_negocio'] < d2 <= r['d'])
    if coberto:
        continue
    mesmos = x.filter(c('company_id') == r['company_id'], c('ano_mes') == r['ano_mes'], c('classe') == r['classe'], c('data_ex') == r['data_ex'])['razao_composta'].unique().to_list()
    if r['esp'] == 'UNT':
        mot = 'preço da UNT, evento registrado só na ' + r['classe_ev']
    elif r['classe_ev'] == 'UNT':
        mot = 'evento só da unit'
    elif r['esp'] != r['esp_ev']:
        continue
    elif r['classe'] in LETRAS and r['classe_ev'] in LETRAS and r['classe_ev'] != r['classe']:
        mot = 'evento de outra letra'
    elif (r['company_id'], r['classe_ev']) in neg and r['classe_ev'] != r['classe']:
        mot = 'letra que negocia (a até 90 dias da data ex)'
    elif any(x[0] == r['company_id'] and x[1] == r['classe'] and x[3] == r['data_ex'] for x in conflitos):
        mot = 'razões diferentes (conflito)'
    elif len([v for v in mesmos if all(abs(v / w - 1) > FOLGA for w in mesmos if w != v)]) > 1 or any(abs(v / w - 1) > FOLGA for v in mesmos for w in mesmos):
        mot = 'razões diferentes na mesma data'
    else:
        mot = 'outro'
    nao_cobertos.append(1)
    rows.append({**{k: r[k] for k in ('company_id', 'ano_mes', 'classe', 'ticker', 'data_negocio', 'd', 'fechamento', 'fator_depois', 'classe_ev', 'data_ex', 'razao_composta')}, 'motivo': mot})
print('pares não cobertos pelo preço:', len(rows))
V = pl.DataFrame(rows) if rows else pl.DataFrame()
if V.height:
    cdm = B.filter(c('finalidade') == 'mensal')
    ent, sem_div = [], []
    for r in V.iter_rows(named=True):
        col = f"p_{r['classe']}"
        q = cdm.filter(c('company_id') == r['company_id'], c('ano_mes') == r['ano_mes'])
        ent.append(bool(q.height and col in q.columns and q[col][0] is not None and q['me_documental'][0] is not None))
        qc = f"q_{r['classe']}"
        sem_div.append(bool(q.height and r['classe'] in LETRAS and q[qc][0] is None and q['q_PN'][0] is not None) if q.height and qc in q.columns else None)
    V = V.with_columns(pl.Series('entra_no_me_documental', ent), pl.Series('especie_sem_divisao_em_classes', sem_div, dtype=pl.Boolean)).sort('company_id', 'ano_mes', 'classe')
    V.write_csv(OUT + '/e5aq_varredura_precos_sem_ajuste.csv')
    print('linhas:', V.height, '| por motivo:', V['motivo'].value_counts().sort('motivo').rows())
    print('entram no me_documental (p_<classe> e me_documental não nulos no mês):', V['entra_no_me_documental'].sum())
    print(V)
    print('(b) evento de outra letra com a espécie sem divisão em classes (a quantidade muda, o preço não):'); print(V.filter(c('motivo') == 'evento de outra letra', c('especie_sem_divisao_em_classes').fill_null(False)))

# 3. alertas


def alerta(df, s):
    me, v = c('me_documental'), c(s)
    return df.filter((me > 0) & (v > 0) & ((me / v > LIM) | (v / me > LIM)))


print('\n### 3. alertas, limite', LIM)
jm = M.select(*K, 'me_documental', 'mktcap_serie_v2').join(B.select(*K, c('me_documental').alias('me_q'), c('mktcap_serie_v2').alias('s_q')), on=K, how='full', coalesce=True)
for base, jj in (('_e5ap', j.select(*K, 'me_documental', 'mktcap_serie_v2', c('me_documental_q').alias('me_q'), c('mktcap_serie_v2_q').alias('s_q'))), ('_e5am', jm)):
    for nome, f in (('serie_diverge (mensal)', c('finalidade') == 'mensal'), ('capitalizacao_referencia (formação)', c('finalidade') != 'mensal')):
        z = jj.filter(f)
        a0 = alerta(z, 'mktcap_serie_v2').select(K)
        b0 = z.filter((c('me_q') > 0) & (c('s_q') > 0) & ((c('me_q') / c('s_q') > LIM) | (c('s_q') / c('me_q') > LIM))).select(K)
        so, no = a0.join(b0, on=K, how='anti'), b0.join(a0, on=K, how='anti')
        print(f'{nome}, contra {base}: antes {a0.height} | _e5aq {b0.height} | somem {so.height} | novos {no.height}')
        if base == '_e5ap':
            print('  somem:', so.sort(K).rows()); print('  novos:', no.sort(K).rows())
