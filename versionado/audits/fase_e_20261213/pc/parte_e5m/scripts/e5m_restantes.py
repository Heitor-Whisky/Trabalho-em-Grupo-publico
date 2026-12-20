"""E5m: (a) as 51 linhas que a data da entrega mudava (sem_data_opcoes.csv da E5l): quais seguem com o saldo sem data e por quê (empate de referência com posição datada já entregue);
(b) espécie com zero emitidas cuja tesouraria foi zerada: o ITR/DFP seguinte mostra o saldo na outra espécie?  (c) mesmo saldo na outra espécie: o ITR/DFP anterior, já entregue, dá a espécie?
(d) as linhas que mudam fora da tesouraria: novas em relação à E5l.
Uso: e5m_restantes.py <sem_data_opcoes.csv da E5l> <pacote r3> <pacote e5l> <pacote e5m> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
O, R, J, N, E = [Path(x) for x in sys.argv[1:6]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5l', J), ('e5m', N))}
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
def lin(n, k): return T[n].select(*K, 'a', 'd', pl.lit(k).alias('especie'), c('me_documental').alias('me'), c(f'tes_{k}').alias('tes'), c(f'tes_doc_{k}').cast(pl.String).alias('tes_doc'), c(f'tes_ref_original_{k}').cast(pl.Date).alias('tes_ref'), c(f'doc_{k}').cast(pl.String).alias('doc_emitidas'), c(f'emitidas_{k}').alias('emitidas'))
A = pl.concat([lin('e5m', k) for k in ('ON', 'PN')])
o = pl.read_csv(O, infer_schema_length=None, schema_overrides={'doc': pl.String}); o = o.with_columns(company_id=pl.lit('BR_CVM_') + c('company_id').str.replace('BR_CVM_', ''))
o = o.select(*K, 'especie', 'doc', 'saldo_sem_data', 'saldo_e5k', 'me_e5k', 'antigo').join(A, on=K + ['especie'])
sd = pl.read_csv(S / 'posicoes_sem_data_e5m.csv', infer_schema_length=None, schema_overrides={'doc_id': pl.String}).select('company_id', 'especie', c('doc_id').alias('tes_doc'), c('ref_esperada').str.to_date().alias('tes_ref')).with_columns(usa=pl.lit(True))
o = o.join(sd, on=['company_id', 'especie', 'tes_doc', 'tes_ref'], how='left').with_columns(c('usa').fill_null(False)); f = []
for r in o.iter_rows(named=True):
    q = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']) & (c('data_ref') == r['tes_ref']) & (c('data_pub') <= r['a']) & (c('doc_id') != r['tes_doc'])).join(sd.select('company_id', 'especie', c('tes_doc').alias('doc_id')), on=['company_id', 'especie', 'doc_id'], how='anti').sort('data_pub')
    u = q.to_dicts()[-1] if q.height else None
    f.append({**r, 'datada_mesma_ref': u and u['doc_id'], 'datada_tipo': u and u['tipo_doc'], 'datada_pub': u and u['data_pub'], 'datada_saldo': u and u['tesouraria'], 'ef_contra_e5k': r['me'] / r['me_e5k'] - 1 if r['me'] and r['me_e5k'] else None})
F = pl.DataFrame(f, infer_schema_length=None); F.write_csv(S / 'sem_data_restantes.csv')
G = F.filter(c('antigo')).with_columns(sit=pl.when(~c('usa')).then(pl.lit('corrigida')).when(c('datada_saldo').is_not_null() & (c('datada_saldo') != c('saldo_sem_data'))).then(pl.lit('fica: empate com posição datada já entregue')).otherwise(pl.lit('fica: sem posição datada na mesma referência')))
res['situacao'] = F.group_by('antigo', 'usa', 'finalidade').len().sort('antigo', 'usa').to_dicts()
res['antigas'] = G.group_by('sit', 'finalidade', 'company_id').agg(pl.len(), c('ano_mes').sort().str.join(' '), ef=c('ef_contra_e5k').abs().max()).sort('sit', 'company_id').to_dicts()
z = []
for k, ou in (('PN', 'ON'), ('ON', 'PN')):
    m = lin('e5m', k).join(lin('e5l', k).select(*K, c('me').alias('me_e5l')), on=K).join(lin('r3', k).select(*K, c('me').alias('me_r3')), on=K).join(lin('e5m', ou).select(*K, c('tes').alias('tes_outra'), c('emitidas').alias('emitidas_outra')), on=K).filter(c('me').is_not_null() & c('me_e5l').is_null() & (c('emitidas') == 0))
    for r in m.iter_rows(named=True):
        q = P.filter((c('company_id') == r['company_id']) & c('tipo_doc').is_in(['ITR', 'DFP']) & (c('data_ref') > r['d'] - pl.duration(days=1)) & (c('data_ref') != r['tes_ref'])).sort('data_ref', 'data_pub'); pr = q['data_ref'].min()
        g = {x['especie']: x['tesouraria'] for x in q.filter(c('data_ref') == pr).iter_rows(named=True)}
        w = P.filter((c('company_id') == r['company_id']) & (c('especie') == k) & (c('doc_id') == r['tes_doc']) & (c('data_ref') == r['tes_ref']))['tesouraria'].to_list()
        z.append({x: r[x] for x in K + ['especie', 'tes_doc', 'tes_ref', 'me', 'me_r3', 'tes_outra', 'emitidas_outra']} | {'saldo_zerado': w[0] if w else None, 'itr_seguinte': pr, 'itr_seguinte_na_especie': g.get(k), 'itr_seguinte_na_outra': g.get(ou)})
Z = pl.DataFrame(z, infer_schema_length=None).sort(*K); Z.write_csv(S / 'especie_sem_emissao_zerada.csv'); res['especie_sem_emissao_zerada'] = Z.to_dicts()
h = []
for k, ou in (('ON', 'PN'), ('PN', 'ON')):
    for r in T['e5m'].filter(c(f'tesouraria_para_leitura_{k}') == 'mesmo_saldo_na_outra_especie').iter_rows(named=True):
        q = P.filter((c('company_id') == r['company_id']) & c('tipo_doc').is_in(['ITR', 'DFP']) & (c('data_pub') <= r['a'])).sort('data_ref', 'data_pub'); rr = r[f'tes_ref_original_{k}']; ant = q.filter(c('data_ref').cast(pl.String) < str(rr)[:10])['data_ref'].max()
        v = lambda dt: {x['especie']: x['tesouraria'] for x in q.filter(c('data_ref').cast(pl.String) == str(dt)[:10]).iter_rows(named=True)}
        h.append({x: r[x] for x in K} | {'especie_na_lista': k, 'fre': r[f'tes_doc_{k}'], 'ref': rr, 'itr_dfp_mesma_data': v(rr), 'itr_anterior_ref': ant, 'itr_anterior': v(ant)})
res['mesmo_saldo'] = h
def fora(n):
    d = T[n].join(T['r3'], on=K, suffix='_r'); cs = [x for x in T['r3'].columns if x in T[n].columns and x not in K and not any(y in x for y in ('tes', 'me_', 'circ', 'q_', 'estado'))]
    x = pl.concat([d.filter(c(y).cast(pl.String).ne_missing(c(y + '_r').cast(pl.String))).select(*K, pl.lit(y).alias('coluna')) for y in cs]); return x
fm, fl = fora('e5m'), fora('e5l'); nv = fm.join(fl, on=K + ['coluna'], how='anti')
res['fora_da_tesouraria_novas_contra_e5l'] = nv.group_by('coluna').agg(pl.struct(K).n_unique().alias('linhas'), c('company_id').unique().sort().str.join(' ').alias('cias')).to_dicts()
(S / 'resumo_restantes.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', y) for y in b]
