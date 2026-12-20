"""E5j: tesouraria_alcanca_as_emitidas. O filtro compara a posição (data_ref) com as emitidas do mesmo FRE; aqui, com as emitidas da classe na tabela na data mais próxima de data_ref.
Uso: e5j_alcanca.py <pacote e5j> <staging>"""
import sys
from pathlib import Path
import polars as pl
N, E = Path(sys.argv[1]), Path(sys.argv[2]); c = pl.col
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').filter(c('causa_leitura') == 'tesouraria_alcanca_as_emitidas')
T = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet').filter(c('finalidade') == 'mensal')
o = []
for r in P.iter_rows(named=True):
    t = T.filter(c('company_id') == r['company_id']).select('d', 'ano_mes', c(f"emitidas_{r['especie']}").alias('em')).drop_nulls('em')
    z = t.with_columns(x=(c('d') - r['data_ref']).dt.total_days().abs()).sort('x').head(1).to_dicts() if t.height else []
    z = z[0] if z else {'em': None, 'x': None, 'ano_mes': None}
    o.append({'company_id': r['company_id'], 'especie': r['especie'], 'doc_id': str(r['doc_id']), 'data_ref': r['data_ref'], 'data_pub': r['data_pub'], 'tesouraria': r['tesouraria'], 'emitidas_no_fre': r['emitidas_no_fre'],
              'emitidas_tabela_perto': z['em'], 'mes_tabela': z['ano_mes'], 'dias': z['x'], 'possivel_na_data': z['em'] is not None and z['x'] <= 200 and 0 < r['tesouraria'] < z['em']})
O = pl.DataFrame(o, infer_schema_length=None); O.write_csv(E / 'leitura/alcanca_emitidas_conferida.csv')
g = O.group_by('company_id', 'especie').agg(n=pl.len(), possivel=c('possivel_na_data').sum(), fora=((c('dias') > 200) | c('dias').is_null()).sum(), refs=c('data_ref').min().cast(pl.String) + '..' + c('data_ref').max().cast(pl.String), tes=c('tesouraria').max(), em_fre=c('emitidas_no_fre').max(), em_tab=c('emitidas_tabela_perto').max()).sort('company_id')
print('total', O.height, 'possiveis na data', O['possivel_na_data'].sum()); [print(x) for x in g.rows()]
