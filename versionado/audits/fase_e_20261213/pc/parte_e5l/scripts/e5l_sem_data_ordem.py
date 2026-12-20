"""E5l: nas linhas que mudam contra a E5k por causa das posições datadas pela entrega: de que FRE vem o saldo, quando ele apareceu pela primeira vez no FRE do mesmo ano, e qual posição datada ele tirou.
Uso: e5l_sem_data_ordem.py <pacote e5l> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
N, E = [Path(x) for x in sys.argv[1:3]]; c = pl.col; S = E / 'leitura'; K = ['company_id', 'finalidade', 'ano_mes']
u = pl.read_csv(S / 'linhas_com_posicao_sem_data.csv', infer_schema_length=None).filter(c('tes').ne_missing(c('tes_e5k'))).with_columns(c('doc_id').cast(pl.String))
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
z = pl.read_csv(S / 'posicoes_sem_data_e5l.csv', infer_schema_length=None).with_columns(c('doc_id').cast(pl.String), c('data_pub').cast(pl.String).str.to_date())
ev = pl.read_parquet(N / 'dados/eventos_composicao.parquet')
o = []
for r in u.iter_rows(named=True):
    q = z.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']))
    pub = q.filter(c('doc_id') == r['doc_id'])['data_pub'][0]; bruto = q.filter(c('doc_id') == r['doc_id'])['q_e5l'][0]
    # primeira entrega com o mesmo saldo sem data, dentro de 365 dias
    prim = q.filter((c('q_e5l') == bruto) & (c('data_pub') <= pub) & ((pl.lit(pub) - c('data_pub')).dt.total_days() <= 365))['data_pub'].min()
    ant = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']) & (c('doc_id') == str(r['doc_e5k'])) & (c('data_ref').cast(pl.String) == str(r['ref_e5k'])))
    cl = [r['especie']] + (['PNA'] if r['especie'] == 'PN' else [])
    e = ev.filter((c('company_id') == r['company_id']) & c('classe').is_in(cl) & (c('data_ex') > prim) & (c('data_ex') <= pub))
    o.append({k: r[k] for k in K + ['especie']} | {'doc': r['doc_id'], 'entrega': pub, 'saldo_sem_data': bruto, 'primeira_entrega_do_saldo': prim, 'doc_e5k': r['doc_e5k'], 'ref_e5k': r['ref_e5k'], 'saldo_e5k': ant['tesouraria'][0] if ant.height else None,
             'ref_e5k_depois_da_1a_entrega': str(r['ref_e5k']) > str(prim), 'evento_entre_1a_entrega_e_esta': ' '.join(f"{x['data_ex']}:{x['razao_composta']:.4g}" for x in e.iter_rows(named=True)), 'tes_e5l': r['tes'], 'tes_e5k': r['tes_e5k'], 'ef': r['ef_e5k']})
O = pl.DataFrame(o, infer_schema_length=None).sort('company_id', 'finalidade', 'ano_mes'); O.write_csv(S / 'sem_data_ordem.csv')
g = O.group_by('company_id', 'finalidade', 'especie', 'doc', 'entrega', 'saldo_sem_data', 'primeira_entrega_do_saldo', 'doc_e5k', 'ref_e5k', 'saldo_e5k', 'ref_e5k_depois_da_1a_entrega', 'evento_entre_1a_entrega_e_esta').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('tes_e5l').first(), c('tes_e5k').first()).sort('company_id', 'finalidade', 'de')
for x in g.iter_rows(named=True): print({k: str(v) for k, v in x.items()})
res = {'linhas': O.select(K).unique().height, 'ref_e5k_depois': dict(O.filter(c('ref_e5k_depois_da_1a_entrega')).group_by('finalidade').agg(pl.struct(K).n_unique()).iter_rows())}
(S / 'resumo_sem_data_ordem.json').write_text(json.dumps(res, indent=1), encoding='utf8', newline='\n'); print(res)
for k, e_, a, b in (('020931', 'ON', 2011, 2012), ('020036', 'ON', 2021, 2023), ('019763', 'ON', 2011, 2013), ('021016', 'ON', 2012, 2013), ('003980', 'PN', 2011, 2012)):
    print('--', k, [(x[0], str(x[1]), x[2], x[3], str(x[4]), str(x[5])) for x in P.filter(c('company_id').str.ends_with(k) & (c('especie') == e_) & c('data_pub').dt.year().is_between(a, b) & (c('data_ref').dt.year() >= a)).group_by('tipo_doc', 'data_ref', 'tesouraria').agg(pl.len(), c('data_pub').min(), c('data_pub').max().alias('z')).sort('data_ref').rows()])
