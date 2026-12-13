"""Mostra os metadados que as contas da 022179 em 2014-09 recebem do doador ao mudar de rota (o doador é a receita de valor provado por pessoa)."""
import json, sys
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route
trilha, regra = sys.argv[1:3]
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
nomes = list(S['accounts']) + list(S['companions']) + list(S['followers'])
pf = pq.ParquetFile(trilha)
g = {}
for lote in pf.iter_batches(batch_size=20000):
    t = pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes) & (pl.col('company_id') == 'BR_CVM_022179'))
    for r in t.iter_rows(named=True):
        if str(r['reference_date'])[:10] == '2014-09-30': g[r['variable']] = r
copia = {n: dict(r) for n, r in g.items()}
dre_route.apply('BR_CVM_022179', '2014-09-30', copia, S, 'x')
for n in ('revenue_ttm', 'ebit_ttm', 'net_income_total_ttm'):
    a, d = g[n], copia[n]
    print(n)
    for c in ('value', 'formula', 'calculation_route', 'evidence_class', 'component_documents', 'canonical_components', 'calculation_warnings'):
        if c in a and a.get(c) != d.get(c) or n == 'revenue_ttm' and c in a:
            print(f'   {c}: {str(a.get(c))[:160]}  ->  {str(d.get(c))[:160]}')
    print('   nota:', json.dumps(json.loads(d.get('calculation_json') or '{}').get(dre_route.KEY), ensure_ascii=False)[:600])
