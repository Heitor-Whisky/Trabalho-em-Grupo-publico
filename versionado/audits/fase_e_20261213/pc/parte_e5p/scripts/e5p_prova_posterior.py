"""E5p: (a) as 33 linhas que a E5o usava com posição só depois contradita, uma a uma; (b) todas as linhas com a marca tesouraria_prova_posterior; (c) o B1 (leitura_desde da lista e linhas);
(d) toda linha que muda da E5o para a E5p, classificada; (e) colunas que mudam. Uso: e5p_prova_posterior.py <pacote r3> <pacote e5o> <pacote e5p> <usa_posicao_contradita_depois.csv da e5o> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, O, N = [Path(x) for x in sys.argv[1:4]]; E = Path(sys.argv[5]); S = E / 'leitura'; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; res = {}
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5o', O), ('e5p', N))}
L = {n: pl.read_parquet(p / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String)) for n, p in (('e5o', O), ('e5p', N))}
D = {}
for r in pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').iter_rows(named=True): D[(r['company_id'], r['especie'], str(r['doc_id']), str(r['data_ref']))] = r['tipo_doc']
g = {n: {tuple(r[k] for k in K): r for r in t.iter_rows(named=True)} for n, t in T.items()}
U = pl.read_csv(sys.argv[4], infer_schema_length=0); alvo = {tuple(r) for r in U.select(K).unique().rows()}
esp = {}
for r in U.iter_rows(named=True): esp.setdefault(tuple(r[k] for k in K), []).append(r['especie'])
def linha(k, so=None):
    z, o, r3 = g['e5p'][k], g['e5o'][k], g['r3'][k]; x = dict(zip(K, k)) | {'a': z['a'], 'd': z['d'], 'especies_contraditas': ' '.join(sorted(esp.get(k, [])))}
    x |= {'me_r3': r3['me_documental'], 'me_e5o': o['me_documental'], 'me_e5p': z['me_documental'], 'ef_vs_e5o': z['me_documental'] / o['me_documental'] - 1 if z['me_documental'] and o['me_documental'] else None, 'ef_vs_r3': z['me_documental'] / r3['me_documental'] - 1 if z['me_documental'] and r3['me_documental'] else None}
    for e in ('ON', 'PN'):
        for n, y in (('e5o', o), ('e5p', z), ('r3', r3)): x[f'tes_{e}_{n}'] = y[f'tes_{e}']
        for n, y in (('e5o', o), ('e5p', z)):
            x[f'doc_{e}_{n}'] = y[f'tes_doc_{e}']; x[f'ref_{e}_{n}'] = y[f'tes_ref_original_{e}']; x[f'tipo_{e}_{n}'] = D.get((k[0], e, str(y[f'tes_doc_{e}']), str(y[f'tes_ref_original_{e}'])))
        x |= {f'emitidas_{e}': z[f'emitidas_{e}'], f'estado_{e}': z[f'estado_{e}'], f'para_leitura_{e}': z[f'tesouraria_para_leitura_{e}'], f'itr_da_data_{e}': z[f'tesouraria_do_itr_da_mesma_data_{e}'], f'data_prova_{e}': z[f'tesouraria_data_prova_{e}'], f'prova_posterior_{e}': z[f'tesouraria_prova_posterior_{e}']}
    return x
A = pl.DataFrame([linha(k) for k in sorted(alvo)], infer_schema_length=None); A.write_csv(S / 'linhas_33.csv')
res['alvo'] = {'linhas': A.height, 'nas_e5p_NA': A['me_e5p'].null_count(), 'itr': A.filter(c('itr_da_data_ON') | c('itr_da_data_PN')).height, 'marca': A.filter(c('prova_posterior_ON') | c('prova_posterior_PN')).height}
res['linhas_33'] = [{k: v for k, v in r.items() if v is not None and v != '' and not k.startswith(('estado',))} for r in A.iter_rows(named=True)]
# (b)
mk = T['e5p'].filter(c('tesouraria_prova_posterior_ON') | c('tesouraria_prova_posterior_PN')); ks = {tuple(r) for r in mk.select(K).rows()}
res['marcadas_prova_posterior'] = {'linhas': len(ks), 'fora_das_33': sorted(ks - alvo), '33_sem_marca': sorted(alvo - ks)}
cs = pl.concat([T['e5p'].filter(c(f'tesouraria_prova_posterior_{e}')).select(*K, c(f'tesouraria_para_leitura_{e}').alias('causa'), c(f'tesouraria_do_itr_da_mesma_data_{e}').alias('itr'), pl.lit(e).alias('especie')) for e in ('ON', 'PN')])
res['marcas_por_causa'] = cs.group_by('finalidade', 'especie', 'causa', 'itr').len().sort('finalidade', 'especie').to_dicts()
res['data_prova_sem_marca_ou_incoerente'] = [k for k, r in g['e5p'].items() for e in ('ON', 'PN') if (r[f'tesouraria_data_prova_{e}'] is not None and (r['a'] < r[f'tesouraria_data_prova_{e}']) != r[f'tesouraria_prova_posterior_{e}']) or (r[f'tesouraria_data_prova_{e}'] is None and r[f'tesouraria_prova_posterior_{e}'])]
# (c) B1
ck = ['company_id', 'especie', 'doc_id', 'data_ref']; j = L['e5o'].join(L['e5p'], on=ck, how='full', suffix='_p', coalesce=True, nulls_equal=True)
v = j.filter(c('causa_leitura').ne_missing(c('causa_leitura_p')) | c('leitura_desde').ne_missing(c('leitura_desde_p'))).select(*ck, 'data_pub', 'causa_leitura', 'causa_leitura_p', 'leitura_desde', 'leitura_desde_p').sort(ck); v.write_csv(S / 'b1_lista_muda.csv')
res['b1'] = {'lista_e5o': L['e5o'].height, 'lista_e5p': L['e5p'].height, 'mudam': v.height, 'mesmo_saldo_total': L['e5p'].filter(c('causa_leitura') == 'mesmo_saldo_na_outra_especie').height}; res['b1_mudam'] = v.to_dicts()
res['mesmo_saldo_linhas'] = {n: sorted(tuple(r) for r in t.filter(pl.any_horizontal([c(f'tesouraria_para_leitura_{e}') == 'mesmo_saldo_na_outra_especie' for e in ('ON', 'PN')]).fill_null(False)).select(K).rows()) for n, t in T.items() if n != 'r3'}
# (d, e)
com = [x for x in T['e5o'].columns if x in T['e5p'].columns and x not in K]; col, mud = {}, set()
for k, o in g['e5o'].items():
    for x in com:
        if o[x] != g['e5p'][k][x] and not (isinstance(o[x], float) and isinstance(g['e5p'][k][x], float) and (o[x] != o[x] or abs(o[x] - g['e5p'][k][x]) <= 1e-9 * max(1, abs(o[x])))): col.setdefault(x, set()).add(k); mud.add(k)
res['mudam_e5o_e5p'] = {'linhas': len(mud), 'nas_33': len(mud & alvo), 'fora': sorted(mud - alvo), '33_que_nao_mudam': sorted(alvo - mud), 'mesmas_chaves': set(g['e5o']) == set(g['e5p'])}
res['colunas'] = {x: len(y) for x, y in sorted(col.items(), key=lambda z: -len(z[1]))}; res['colunas_novas'] = [x for x in T['e5p'].columns if x not in T['e5o'].columns]
pl.DataFrame([linha(k) for k in sorted(mud)] or [{}], infer_schema_length=None).write_csv(S / 'mudam_e5o_e5p_detalhe.csv')
(S / 'resumo_prova_posterior.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k); [print('  ', y) for y in (x if isinstance(x, list) else [x])]
