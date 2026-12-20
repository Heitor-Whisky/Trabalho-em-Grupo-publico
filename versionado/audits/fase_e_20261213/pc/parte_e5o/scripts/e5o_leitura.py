"""E5o: as linhas que a lista de leitura deixa sem valor (tesouraria_para_leitura_ON/PN), por causa, e as que escapam.
(a) marcadas: linhas e formações por causa; a capitalização é mesmo nula? a espécie marcada tem ação emitida? a linha tinha valor na r3?
(b) escapes: (b1) a posição usada está na lista, com leitura_desde <= a, e a linha não está marcada; (b2) há posição da lista, conhecida em a, mais recente que a usada (até d, ou até 200 dias depois),
    que difere mais de 0,5% da usada com e sem os eventos, e a linha tem valor sem marca.
(c) a lista: posições por causa e companhia; (d) os casos pedidos; (e) colunas que mudam fora da tesouraria.
Uso: e5o_leitura.py <pacote r3> <pacote e5m> <pacote e5o> <staging>"""
import json, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
R, J, N, E = [Path(x) for x in sys.argv[1:5]]; c = pl.col; S = E / 'leitura'; S.mkdir(parents=True, exist_ok=True)
K = ['company_id', 'finalidade', 'ano_mes']; res = {}
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String))
L.write_csv(S / 'posicoes_para_leitura.csv')
res['lista'] = L.group_by('causa_leitura').agg(posicoes=pl.len(), companhias=c('company_id').n_unique(), documentos=c('doc_id').n_unique()).sort('causa_leitura').to_dicts() + [{'total': L.height, 'companhias': L['company_id'].n_unique()}]
L.group_by('causa_leitura', 'company_id', 'especie').agg(posicoes=pl.len(), de=c('data_ref').min(), ate=c('data_ref').max()).sort('causa_leitura', 'company_id', 'especie').write_csv(S / 'posicoes_por_causa_e_companhia.csv')
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5m', J), ('e5o', N))}
t = T['e5o'].with_columns([c(f'tes_doc_{k}').cast(pl.String) for k in ('ON', 'PN')])
for n in ('r3', 'e5m'):
    t = t.join(T[n].select(K + [c(x).alias(f'{x}_{n}') for x in ('me_documental', 'tes_ON', 'tes_PN', 'emitidas_ON', 'emitidas_PN')]), on=K, how='left')
m = pl.concat([t.filter(c(f'tesouraria_para_leitura_{k}').is_not_null()).select(*K, pl.lit(k).alias('classe'), c(f'tesouraria_para_leitura_{k}').alias('causa'), 'me_documental', 'me_documental_r3', 'me_documental_e5m', c(f'tes_{k}').alias('tes'), c(f'tes_{k}_r3').alias('tes_r3'),
                 c(f'tes_doc_{k}').alias('doc'), c(f'tes_ref_original_{k}').alias('ref'), pl.coalesce(c(f'emitidas_{k}'), c(f'emitidas_{k}_r3')).alias('emitidas')) for k in ('ON', 'PN')])
m = m.with_columns(nulo=c('me_documental').is_null(), sem_emissao=c('emitidas').fill_null(0) == 0, tinha_valor_r3=c('me_documental_r3') > 0)
m.sort(K).write_csv(S / 'linhas_para_leitura.csv')
res['marcadas_por_causa'] = m.group_by('finalidade', 'causa').agg(linhas=pl.struct(K).n_unique(), companhias=c('company_id').n_unique(), nulas=pl.struct(K).filter(c('nulo')).n_unique(), sem_emissao=pl.struct(K).filter(c('sem_emissao')).n_unique(), perdem_valor_da_r3=pl.struct(K).filter(c('nulo') & c('tinha_valor_r3')).n_unique()).sort('finalidade', 'causa').to_dicts()
res['marcadas_total'] = m.group_by('finalidade').agg(linhas=pl.struct(K).n_unique(), companhias=c('company_id').n_unique(), nulas=pl.struct(K).filter(c('nulo')).n_unique(), perdem_valor_da_r3=pl.struct(K).filter(c('nulo') & c('tinha_valor_r3')).n_unique(), me_r3_perdida_bi=(c('me_documental_r3').filter(c('nulo')).sum() / 1e9).round(2)).to_dicts()
res['marcadas_por_companhia'] = m.group_by('finalidade', 'company_id', 'classe', 'causa').agg(linhas=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), nulas=c('nulo').sum(), perdem_r3=(c('nulo') & c('tinha_valor_r3')).sum(), sem_emissao=c('sem_emissao').sum(), tes=c('tes').first(), tes_r3=c('tes_r3').first(), emitidas=c('emitidas').first()).sort('finalidade', 'company_id', 'classe').to_dicts()
res['nulos'] = {n: {f: x for f, x in z.group_by('finalidade').agg(c('me_documental').is_null().sum()).iter_rows()} for n, z in T.items()}
ga = T['r3'].select(K + [c('me_documental').alias('m0')]).join(t.select(K + ['me_documental', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN']), on=K)
marc = c('tesouraria_para_leitura_ON').is_not_null() | c('tesouraria_para_leitura_PN').is_not_null()
res['perde_valor_sem_marca'] = ga.filter(c('m0').is_not_null() & c('me_documental').is_null() & ~marc).select(K).to_dicts()
res['ganha_valor'] = ga.filter((c('m0').is_null() | (c('m0') == 0)) & (c('me_documental') > 0)).group_by('company_id', 'finalidade').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max()).sort('company_id').to_dicts()
# escapes
ev = defaultdict(list)
for e in pl.read_parquet(N / 'dados/eventos_composicao.parquet').iter_rows(named=True):
    if e['razao_composta']: ev[(e['company_id'], e['classe'])].append((e['data_ex'], e['razao_composta']))
def fator(cid, k, a, b):
    f = 1.0
    for dx, r in ev.get((cid, k)) or (ev.get((cid, 'PNA'), []) if k == 'PN' else []):
        if a < dx <= b: f *= r
    return f
dif = lambda a, b: abs(a - b) > 0.005 * max(abs(a), abs(b), 1.0)
vs = defaultdict(list)
for r in L.iter_rows(named=True): vs[(r['company_id'], r['especie'])].append(r)
b1, b2 = [], []
for r in t.filter(c('company_id').is_in(L['company_id'].unique().to_list())).iter_rows(named=True):
    for k in ('ON', 'PN'):
        if r[f'tesouraria_para_leitura_{k}'] is not None: continue
        u, ref, d = r[f'tes_{k}'], r[f'tes_ref_original_{k}'], r[f'tes_doc_{k}']
        conh = [p for p in vs.get((r['company_id'], k), []) if p['leitura_desde'] <= r['a'] and p['data_pub'] <= r['a'] and p['data_ref'] is not None and (p['data_ref'] - r['d']).days <= 200]
        base = {x: r[x] for x in K} | {'classe': k, 'tes': u, 'doc': d, 'ref': ref, 'emitidas': r[f'emitidas_{k}'], 'me': r['me_documental'], 'me_r3': r['me_documental_r3']}
        for p in conh:
            if d is not None and p['doc_id'] == d and p['data_ref'] == ref: b1.append(base | {'causa': p['causa_leitura'], 'q_lista': p['tesouraria']})
        cand = [p for p in conh if p['tesouraria'] is not None and (ref is None or p['data_ref'] > ref) and dif(u or 0.0, p['tesouraria']) and dif(u or 0.0, p['tesouraria'] * fator(r['company_id'], k, p['data_ref'], r['d']))]
        if cand and r['me_documental'] is not None:
            p = max(cand, key=lambda x: (x['data_ref'], x['data_pub'])); b2.append(base | {'causa': p['causa_leitura'], 'doc_lista': p['doc_id'], 'ref_lista': p['data_ref'], 'pub_lista': p['data_pub'], 'q_lista': p['tesouraria'], 'dias_ref_menos_d': (p['data_ref'] - r['d']).days})
for nome, x in (('escape_posicao_usada_na_lista', b1), ('escape_posicao_mais_recente_na_lista', b2)):
    z = pl.DataFrame(x, infer_schema_length=None)
    if z.height:
        z.write_csv(S / f'{nome}.csv')
        ex = [c(q).first() for q in ('tes', 'doc', 'ref', 'q_lista', 'emitidas')] + ([c(q).first() for q in ('doc_lista', 'ref_lista', 'pub_lista')] + [c('dias_ref_menos_d').min().alias('dias_min'), c('dias_ref_menos_d').max().alias('dias_max')] if 'doc_lista' in z.columns else [])
        res[nome] = [{'linhas': dict(z.group_by('finalidade').agg(pl.struct(K).n_unique()).iter_rows())}] + z.group_by('finalidade', 'company_id', 'classe', 'causa').agg(linhas=pl.len(), com_valor=c('me').is_not_null().sum(), de=c('ano_mes').min(), ate=c('ano_mes').max(), *ex).sort('finalidade', 'company_id').to_dicts()
    else: res[nome] = []
# casos
cs = ['021393', '009415', '018465', '019909', '020710', '020982', '020974', '021040', '020575', '014460', '017655', '012793', '005312', '020788', '022551', '006173', '020494', '009393', '004030', '021091', '021130', '021180', '004170', '023221', '021350', '024112', '025275', '012653', '020931', '003980']
j = t.filter(c('company_id').str.slice(-6).is_in(cs)).with_columns(dif_r3=c('me_documental').ne_missing(c('me_documental_r3')) | c('tes_ON').ne_missing(c('tes_ON_r3')) | c('tes_PN').ne_missing(c('tes_PN_r3')))
v = ['me_documental', 'me_documental_r3', 'me_documental_e5m', 'tes_ON', 'tes_ON_r3', 'tes_ON_e5m', 'tes_PN', 'tes_PN_r3', 'tes_PN_e5m', 'tes_doc_ON', 'tes_doc_PN', 'tes_ref_original_ON', 'tes_ref_original_PN', 'emitidas_ON', 'emitidas_PN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN']
j.filter(c('dif_r3') | marc).select(K + v).sort(K).write_csv(S / 'casos_pedidos.csv')
res['casos'] = j.group_by('company_id', 'finalidade').agg(linhas=pl.len(), mudam_r3=c('dif_r3').sum(), marcadas=marc.sum(), de=c('ano_mes').filter(marc).min(), ate=c('ano_mes').filter(marc).max(), nulas=c('me_documental').is_null().sum(), nulas_r3=c('me_documental_r3').is_null().sum(), zeros=(c('me_documental') == 0).sum(), dif_bi=((c('me_documental') - c('me_documental_r3')).sum() / 1e9).round(3)).sort('company_id', 'finalidade').to_dicts()
# fora da tesouraria
fora = []
o, n = T['r3'], T['e5o']
comuns = [x for x in n.columns if x in o.columns and x not in K]
w = o.select(K + comuns).join(n.select(K + [c(x).alias(x + '§') for x in comuns]), on=K, how='inner')
mk = n.select(K + [marc.alias('marcada')])
w = w.join(mk, on=K)
for x in comuns:
    q = w.filter(c(x).cast(pl.String).ne_missing(c(x + '§').cast(pl.String)) if o[x].dtype != pl.Float64 else (c(x) - c(x + '§')).abs().gt(1e-9).fill_null(c(x).is_null() != c(x + '§').is_null()))
    if q.height: fora.append({'coluna': x, 'linhas': q.height, 'marcadas': q['marcada'].sum(), 'companhias': q['company_id'].n_unique(), 'quais_nao_marcadas': ' '.join(sorted({i[-6:] for i in q.filter(~c('marcada'))['company_id'].to_list()})[:15])})
res['colunas_que_mudam'] = sorted(fora, key=lambda z: -z['linhas']); res['colunas_novas'] = [x for x in n.columns if x not in o.columns]
(S / 'resumo_leitura.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k); [print('  ', y) for y in (x if isinstance(x, list) else [x])]
