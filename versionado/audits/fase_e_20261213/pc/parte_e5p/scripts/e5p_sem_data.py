"""E5p: (a) as 58 posições do RAD sem data no XML: referência nova, se a datada venceu, linhas que as usam e o que muda contra E5k e E5o;
(b) o mesmo problema em geral, dados abertos e RAD: posições do exercício em curso (referência = entrega, porque o fim do exercício falta ou é posterior à entrega), quantas linhas as usam e
em quantas o saldo é antigo. Antigo: a mesma quantidade já constava de posição com referência anterior e há posição datada entre as duas, conhecida em a, que difere mais de 0,1% e de 1.000 ações.
Uso: e5p_sem_data.py <pacote r3> <pacote e5k> <pacote e5o> <pacote e5p> <posicoes_data_0001.csv e blocos_data_0001.csv da E5k (pasta)> <staging>"""
import json, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
R, K_, J, N, Z, E = [Path(x) for x in sys.argv[1:7]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
le = lambda p: pl.read_parquet(p / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
P = le(N); cap = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5k', K_), ('e5o', J), ('e5p', N))}
def linhas(k):
    t = cap['e5p'].select(*K, 'a', 'd', c('me_documental').alias('me'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas'), c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.Date, strict=False).alias('data_ref')).with_columns(especie=pl.lit(k))
    for n in ('r3', 'e5k', 'e5o'):
        t = t.join(cap[n].select(*K, c('me_documental').alias(f'me_{n}'), c(f'tes_{k}').alias(f'tes_{n}')), on=K)
    return t
T = pl.concat([linhas(k) for k in ('ON', 'PN')])
# (a)
z = pl.read_csv(Z / 'posicoes_data_0001.csv', infer_schema_length=None).select('company_id', 'especie', c('doc_id').cast(pl.String), c('data_pub').cast(pl.String).str.to_date().alias('entrega'), c('tesouraria').alias('q'))
b = pl.read_csv(Z / 'blocos_data_0001.csv', infer_schema_length=None).select(c('doc_id').cast(pl.String), pl.when(c('especie').cast(pl.String) == '1').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'), c('ultimo_exercicio_datado').cast(pl.String).str.slice(0, 10).str.to_date().alias('ult'))
z = z.join(b, on=['doc_id', 'especie'], how='left').with_columns(ref_esperada=pl.min_horizontal('entrega', c('ult').dt.offset_by('1y')))
x = z.join(P.filter(c('tipo_doc') == 'FRE_tesouraria').select('company_id', 'especie', 'doc_id', c('data_ref').alias('ref_esperada'), c('tesouraria').alias('q_e5p')), on=['company_id', 'especie', 'doc_id', 'ref_esperada'], how='left')
res['posicoes'] = {'total': x.height, 'data_0001': P.filter(c('data_ref').dt.year() < 1900).height, 'com_o_saldo_sem_data': x.filter(c('q') == c('q_e5p')).height, 'outra_quantidade_na_referencia': x.filter(c('q') != c('q_e5p')).height, 'ausentes': x['q_e5p'].is_null().sum(), 'referencia_igual_a_entrega': x.filter(c('ref_esperada') == c('entrega')).height}
x.write_csv(S / 'posicoes_sem_data_e5p.csv')
u = T.join(x.filter(c('q') == c('q_e5p')).select('company_id', 'especie', 'doc_id', c('ref_esperada').alias('data_ref'), 'entrega', 'q'), on=['company_id', 'especie', 'doc_id', 'data_ref'])
res['linhas_que_usam'] = dict(u.group_by('finalidade').agg(pl.struct(K).n_unique()).iter_rows())
ids = z['company_id'].unique().to_list(); v = T.filter(c('company_id').is_in(ids)); v = v.filter(c('tes').ne_missing(c('tes_e5k')) | c('tes').ne_missing(c('tes_e5o'))); v.write_csv(S / 'sem_data_muda.csv')
for n in ('e5k', 'e5o'):
    w = v.filter(c('tes').ne_missing(c(f'tes_{n}')))
    res[f'muda_contra_{n}'] = w.group_by('company_id', 'especie', 'finalidade').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes=c('tes').unique().sort(), antes=c(f'tes_{n}').unique().sort(), ef=(c('me') / c(f'me_{n}') - 1).abs().max()).sort('company_id', 'finalidade').to_dicts()
# (b)
A = pl.read_parquet(N / 'camada_dados/dados/fre_tesouraria.parquet').with_columns(c('ID_Documento').cast(pl.String)).filter(c('Valor_Mobiliario') == 'Ações')
A = A.with_columns(fim=c('Data_Fim_Exercicio_Social').str.to_date(strict=False), ent=c('data_entrega').str.to_date(strict=False))
res['dados_abertos_linhas'] = {'total': A.height, 'sem_data': A['fim'].is_null().sum(), 'data_antes_de_1900': A.filter(c('fim').dt.year() < 1900).height, 'fim_depois_da_entrega': A.filter(c('fim') > c('ent')).height, 'documentos_sem_data': A.filter(c('fim').is_null())['ID_Documento'].n_unique(), 'documentos_fim_depois': A.filter(c('fim') > c('ent'))['ID_Documento'].n_unique(), 'entrega_nula': A['ent'].is_null().sum()}
ab = set(A['ID_Documento'].to_list()); sd = set(A.filter(c('fim').is_null())['ID_Documento'].to_list())
C = P.filter((c('tipo_doc') == 'FRE_tesouraria') & (c('data_ref') == c('data_pub'))).with_columns(fonte=pl.when(c('doc_id').is_in(list(sd))).then(pl.lit('aberto_sem_data')).when(c('doc_id').is_in(list(ab))).then(pl.lit('aberto_fim_posterior')).otherwise(pl.lit('rad')))
res['posicoes_em_curso'] = C.group_by('fonte').agg(pl.len(), c('company_id').n_unique().alias('cias'), (c('tesouraria') != 0).sum().alias('com_saldo')).to_dicts()
ev = defaultdict(list)
for e in pl.read_parquet(N / 'dados/eventos_composicao.parquet').iter_rows(named=True):
    if e['razao_composta']: ev[(e['company_id'], e['classe'])].append((e['data_ex'], e['razao_composta']))
def fator(cid, k, a, b_):
    f = 1.0
    for dx, r in ev.get((cid, k)) or (ev.get((cid, 'PNA'), []) if k == 'PN' else []):
        if a < dx <= b_: f *= r
    return f
curso = {(r['company_id'], r['especie'], r['doc_id'], r['data_ref']): r for r in C.iter_rows(named=True)}
pos = defaultdict(list)
for r in P.iter_rows(named=True): pos[(r['company_id'], r['especie'])].append(r)
o = []
for r in T.filter(c('data_ref').is_not_null()).iter_rows(named=True):
    q = curso.get((r['company_id'], r['especie'], r['doc_id'], r['data_ref']))
    if q is None: continue
    ps = [p for p in pos[(r['company_id'], r['especie'])] if p['data_pub'] <= r['a'] and p['data_ref'] is not None and p['tesouraria'] is not None]
    des = min((p['data_ref'] for p in ps if p['tesouraria'] == q['tesouraria'] and p['data_ref'] <= r['data_ref'] and (r['data_ref'] - p['data_ref']).days <= 730), default=r['data_ref'])
    cand = [p for p in ps if des < p['data_ref'] < r['data_ref'] and (p['company_id'], p['especie'], p['doc_id'], p['data_ref']) not in curso]
    p = max(cand, key=lambda y: (y['data_ref'], y['data_pub'])) if cand else None
    alt = p['tesouraria'] * fator(r['company_id'], r['especie'], p['data_ref'], r['d']) if p else None
    dif = None if alt is None or r['tes'] is None else r['tes'] - alt
    ant = dif is not None and abs(dif) > max(1000.0, 0.001 * max(abs(alt), abs(r['tes'])))
    o.append({k: r[k] for k in K + ['especie', 'doc_id', 'data_ref', 'tes', 'tes_r3', 'me', 'me_r3', 'emitidas']} | {'fonte': q['fonte'], 'saldo': q['tesouraria'], 'saldo_desde': des, 'datada_doc': p and p['doc_id'], 'datada_tipo': p and p['tipo_doc'], 'datada_ref': p and p['data_ref'], 'datada_saldo': p and p['tesouraria'], 'antigo': ant, 'pct_emitidas': 100 * abs(dif) / r['emitidas'] if ant and r['emitidas'] else None})
O = pl.DataFrame(o, infer_schema_length=None).sort(*K); O.write_csv(S / 'posicoes_em_curso_usadas.csv')
res['linhas_com_posicao_em_curso'] = O.group_by('fonte', 'finalidade').agg(pl.len(), c('company_id').n_unique().alias('cias'), c('antigo').sum(), c('pct_emitidas').max().round(3).alias('pct_max')).sort('fonte', 'finalidade').to_dicts()
res['antigos_por_companhia'] = O.filter(c('antigo')).group_by('fonte', 'company_id', 'especie', 'finalidade').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes=c('tes').first(), tes_r3=c('tes_r3').first(), saldo_desde=c('saldo_desde').first(), ref=c('data_ref').first(), datada_ref=c('datada_ref').first(), datada_tipo=c('datada_tipo').first(), datada_saldo=c('datada_saldo').first(), pct=c('pct_emitidas').max().round(3)).sort('pct', descending=True, nulls_last=True).to_dicts()
(S / 'resumo_sem_data.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', y) for y in (b if isinstance(b, list) else [b])]
