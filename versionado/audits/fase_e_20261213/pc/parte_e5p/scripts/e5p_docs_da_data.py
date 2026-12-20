"""E5p: para cada uma das 33 linhas e espécie contradita, todos os documentos de tesouraria da companhia na referência usada e a posição da r3 (documento, tipo, referência), com a entrega.
Uso: e5p_docs_da_data.py <pacote r3> <pacote e5p> <staging>"""
import sys, polars as pl
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); R, N, E = [Path(x) for x in sys.argv[1:4]]; c = pl.col
T = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String))
F3 = pl.read_parquet(R / 'dados/capitalizacao_documental.parquet'); T3 = pl.read_parquet(R / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
A = pl.read_csv(E / 'leitura/linhas_33.csv', infer_schema_length=None, try_parse_dates=True); o = []
for r in A.iter_rows(named=True):
    q3 = F3.filter((c('company_id') == r['company_id']) & (c('finalidade') == r['finalidade']) & (c('ano_mes') == r['ano_mes'])).to_dicts()[0]
    for e in r['especies_contraditas'].split():
        ref = r[f'ref_{e}_e5p']; t = T.filter((c('company_id') == r['company_id']) & (c('especie') == e) & (c('data_ref') == ref)).sort('data_pub', 'doc_id')
        itr = t.filter(c('tipo_doc').is_in(['ITR', 'DFP'])); d3 = T3.filter((c('company_id') == r['company_id']) & (c('especie') == e) & (c('doc_id') == str(q3[f'tes_doc_{e}'])) & (c('data_ref') == q3[f'tes_ref_original_{e}']))
        prox = T.filter((c('company_id') == r['company_id']) & (c('especie') == e) & c('tipo_doc').is_in(['ITR', 'DFP'])).with_columns(dd=(c('data_ref') - ref).dt.total_days()).filter(c('dd').abs() <= 100).sort('data_ref')
        o.append({'company_id': r['company_id'], 'finalidade': r['finalidade'], 'ano_mes': r['ano_mes'], 'a': r['a'], 'especie': e, 'ref': ref, 'fre_usado_e5o': r[f'doc_{e}_e5o'], 'q_e5o': r[f'tes_{e}_e5o'], 'versoes_fre': ' | '.join(f"{x['doc_id']} {x['data_pub']} {x['tesouraria']:.0f}" for x in t.filter(c('tipo_doc') == 'FRE_tesouraria').iter_rows(named=True)),
                  'itr_dfp_da_data': ' | '.join(f"{x['tipo_doc']} {x['doc_id']} {x['data_pub']} {x['tesouraria']}" for x in itr.iter_rows(named=True)), 'r3_doc': ' '.join(f"{x['tipo_doc']} {x['doc_id']} ref {x['data_ref']} pub {x['data_pub']}" for x in d3.iter_rows(named=True)), 'q_r3': r[f'tes_{e}_r3'],
                  'itr_dfp_vizinhos': ' | '.join(f"{x['tipo_doc']} {x['data_ref']} pub {x['data_pub']} {x['tesouraria']}" for x in prox.iter_rows(named=True)), 'data_prova': r[f'data_prova_{e}'], 'me_r3': r['me_r3'], 'me_e5o': r['me_e5o'], 'me_e5p': r['me_e5p']})
D = pl.DataFrame(o, infer_schema_length=None); D.write_csv(E / 'leitura/docs_da_data_33.csv')
vis = set()
for x in o:
    k = (x['company_id'], x['especie'], x['finalidade'][:3], str(x['ref']), x['r3_doc'])
    if k in vis: continue
    vis.add(k); print('\n', x['company_id'][-6:], x['finalidade'], x['ano_mes'], x['especie'], 'ref', x['ref'], '| E5o', x['fre_usado_e5o'], x['q_e5o'], '| r3', x['q_r3'], x['r3_doc'], '| prova', x['data_prova']); print('   FRE:', x['versoes_fre'][:900]); print('   ITR/DFP da data:', x['itr_dfp_da_data'] or 'nenhum'); print('   vizinhos:', x['itr_dfp_vizinhos'])
