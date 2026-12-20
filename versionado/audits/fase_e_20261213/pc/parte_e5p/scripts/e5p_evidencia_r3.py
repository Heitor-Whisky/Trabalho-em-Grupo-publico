"""E5p: para cada linha que fica sem valor (marcada, ou PN sem emissão 'inconsistente'), o que o ITR/DFP da mesma data e os FRE entregues depois dizem, e a tesouraria que a r3 usava.
Evidência, não veredito: 'depois' usa documentos futuros só para julgar a r3. Também: chave E da lista, linhas novas contra a E5o e emitidas do 021180.
Uso: e5p_evidencia_r3.py <pacote r3> <pacote e5o> <pacote e5p> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, J, N, E = [Path(x) for x in sys.argv[1:5]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5o', J), ('e5p', N))}
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
m = pl.read_csv(S / 'linhas_para_leitura.csv', infer_schema_length=None).select(*K, 'classe', 'causa', 'ref', 'doc', 'tes_r3', 'me_documental_r3', 'emitidas')
me = T['e5o'].select(*K, c('me_documental').alias('me_e5o'), c('tes_ON').alias('tON'), c('tes_PN').alias('tPN'), 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN')
o = []
for r in m.join(me, on=K, how='left').join(T['e5p'].select(*K, 'a'), on=K).iter_rows(named=True):
    z = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['classe']) & (c('data_ref').cast(pl.String) == str(r['ref'])))
    it = z.filter(c('tipo_doc').is_in(['ITR', 'DFP']) & (c('data_pub') <= r['a']))['tesouraria'].to_list()
    de = z.filter((c('tipo_doc') == 'FRE_tesouraria') & (c('data_pub') > r['a']))['tesouraria'].to_list()
    o.append(r | {'itr_dfp_mesma_data': it[-1] if it else None, 'fre_posteriores': ' '.join(f'{q:.0f}x{de.count(q)}' for q in sorted(set(de))), 'tes_e5o': r[f"t{r['classe']}"], 'marca_e5o': r[f"tesouraria_para_leitura_{r['classe']}"]})
O = pl.DataFrame(o, infer_schema_length=None).drop('tON', 'tPN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN'); O.sort(K).write_csv(S / 'evidencia_r3.csv')
res['por_companhia'] = O.group_by('finalidade', 'company_id', 'classe', 'causa').agg(n=pl.len(), tinha=(c('me_documental_r3') > 0).sum(), me_r3_bi=(c('me_documental_r3').sum() / 1e9).round(2), tes_r3=c('tes_r3').unique().sort(), itr=c('itr_dfp_mesma_data').unique().sort(), fre_depois=c('fre_posteriores').first(), tes_e5o=c('tes_e5o').unique(), marca_e5o=c('marca_e5o').unique(), me_e5o_nulo=c('me_e5o').is_null().sum()).sort('finalidade', 'company_id', 'classe').to_dicts()
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet'); ids = set(L['company_id'].to_list())
res['E_diferente'] = [x | {'E_na_lista': x['E'] in ids} for x in T['e5p'].filter(c('E') != c('company_id')).group_by('company_id', 'E').len().to_dicts()]
em = pl.read_parquet(N / 'dados/acoes_docs_emitidas.parquet').filter(c('company_id').str.ends_with('021180') & (c('especie') == 'ON') & (c('data_pub').dt.year() <= 2011)).select('tipo_doc', c('doc_id').cast(pl.String), 'versao', 'data_ref', 'data_pub', 'emitidas', 'tipo_capital', 'estado_emitidas').sort('data_pub')
em.write_csv(S / 'emitidas_021180.csv'); res['emitidas_021180'] = em.to_dicts()
(S / 'resumo_evidencia_r3.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', y) for y in b]
