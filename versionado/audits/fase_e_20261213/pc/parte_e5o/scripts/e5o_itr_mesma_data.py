"""E5o: as linhas em que o ITR/DFP da mesma data substitui a posição do FRE que está na lista (tesouraria_do_itr_da_mesma_data_ON/PN), e os três dezembros de PN sem emissão.
Uso: e5o_itr_mesma_data.py <pacote r3> <pacote e5m> <pacote e5o> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, J, N, E = [Path(x) for x in sys.argv[1:5]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5m', J), ('e5o', N))}
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet'); o = []
for k in ('ON', 'PN'):
    t = T['e5o'].filter(c(f'tesouraria_do_itr_da_mesma_data_{k}').fill_null(False)).select(*K, 'a', pl.lit(k).alias('classe'), c('me_documental').alias('me'), c(f'tes_{k}').alias('tes'), c(f'tes_doc_{k}').cast(pl.String).alias('doc'), c(f'tes_ref_original_{k}').alias('ref'), c(f'emitidas_{k}').alias('emitidas'), c(f'estado_{k}').alias('estado'))
    for n in ('r3', 'e5m'): t = t.join(T[n].select(*K, c('me_documental').alias(f'me_{n}'), c(f'tes_{k}').alias(f'tes_{n}')), on=K, how='left')
    o.append(t)
O = pl.concat(o).with_columns(ef_r3=c('me') / c('me_r3') - 1)
ca = L.group_by('company_id', c('especie').alias('classe'), c('data_ref').cast(pl.String).alias('ref')).agg(c('causa_leitura').unique().sort().str.join(' '), c('tesouraria').unique().sort().alias('na_lista'))
O = O.with_columns(c('ref').cast(pl.String)).join(ca, on=['company_id', 'classe', 'ref'], how='left').sort(*K); O.with_columns(c('na_lista').list.eval(pl.element().cast(pl.String)).list.join(' ')).write_csv(S / 'itr_da_mesma_data.csv')
res['total'] = O.group_by('finalidade').agg(pl.struct(K).n_unique().alias('linhas'), c('company_id').n_unique().alias('cias'), c('me').is_null().sum().alias('nulas'), (c('tes') == c('tes_r3')).sum().alias('mesma_tes_da_r3'), (c('me') == c('me_r3')).sum().alias('mesmo_valor_da_r3'), (c('me_e5m').is_null() & c('me').is_not_null()).sum().alias('voltam_contra_e5m'), (c('me').sum() / 1e9).alias('me_bi')).to_dicts()
res['por_companhia'] = O.group_by('finalidade', 'company_id', 'classe', 'causa_leitura').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes=c('tes').unique().sort(), tes_r3=c('tes_r3').unique().sort(), tes_e5m=c('tes_e5m').unique().sort(), na_lista=c('na_lista').first(), ef=c('ef_r3').abs().max(), me_bi=(c('me').sum() / 1e9).round(2)).sort('finalidade', 'company_id').to_dicts()
tr = pl.DataFrame({'company_id': ['BR_CVM_005312', 'BR_CVM_020788', 'BR_CVM_022551'], 'ano_mes': ['2011-12', '2018-12', '2014-12']})
w = T['e5o'].filter(c('finalidade') == 'dezembro_formacao').join(tr, on=['company_id', 'ano_mes']).join(T['r3'].select(*K, c('me_documental').alias('me_r3')), on=K)
res['tres_dezembros'] = w.select('company_id', 'ano_mes', 'me_documental', 'me_r3', 'estado_PN', 'tes_PN', 'emitidas_PN').to_dicts()
d = T['e5o'].join(T['e5m'].select(*K, *[c(x).alias(x + '_l') for x in T['e5m'].columns if x not in K]), on=K); cc = []
for x in T['e5m'].columns:
    if x in K: continue
    q = d.filter((c(x) - c(x + '_l')).abs().gt(1e-9).fill_null(c(x).is_null() != c(x + '_l').is_null()) if d[x].dtype == pl.Float64 else c(x).cast(pl.String).ne_missing(c(x + '_l').cast(pl.String)))
    if q.height: cc.append({'coluna': x, 'linhas': q.height, 'cias': ' '.join(sorted({i[-6:] for i in q['company_id'].to_list()}))})
res['colunas_que_mudam_contra_e5m'] = cc
(S / 'resumo_itr_mesma_data.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', y) for y in b]
# a outra espécie das linhas substituídas: de que documento vem, e se coincide com o ITR/DFP que substituiu
y = []
for r in O.iter_rows(named=True):
    ou = 'PN' if r['classe'] == 'ON' else 'ON'
    g = {n: T[n].filter((c('company_id') == r['company_id']) & (c('finalidade') == r['finalidade']) & (c('ano_mes') == r['ano_mes'])).to_dicts()[0] for n in ('r3', 'e5o')}
    p = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').filter((c('company_id') == r['company_id']) & (c('especie') == ou) & (c('doc_id').cast(pl.String) == r['doc']))['tesouraria'].to_list()
    y.append({k_: r[k_] for k_ in K} | {'substituida': r['classe'], 'doc_itr_dfp': r['doc'], 'outra': ou, 'emitidas_outra': g['e5o'][f'emitidas_{ou}'], 'tes_outra': g['e5o'][f'tes_{ou}'], 'doc_outra': str(g['e5o'][f'tes_doc_{ou}']), 'tes_outra_r3': g['r3'][f'tes_{ou}'], 'tes_outra_no_itr_dfp': p[0] if p else None})
pl.DataFrame(y, infer_schema_length=None).write_csv(S / 'itr_da_mesma_data_outra_especie.csv'); print('### outra_especie'); [print('  ', q) for q in y]
