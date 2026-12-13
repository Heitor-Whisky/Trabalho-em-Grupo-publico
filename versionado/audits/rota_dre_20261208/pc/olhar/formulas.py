"""Conta, nas células da DRE com valor, a fórmula, a rota atual (profit_identity.current_route) e a evidence_class; e mostra o efeito do módulo nas células de valor provado por pessoa."""
import json, sys
from collections import Counter
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra, mod = sys.argv[1:4]
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
nomes = list(S['accounts']) + list(S['companions']) + list(S['followers'])
cols = ['company_id','reference_date','variable','value','value_decimal','formula','calculation_json','evidence_class','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date']
cols = [c for c in cols if c in pq.ParquetFile(trilha).schema_arrow.names]
cnt = Counter(); prov = {}; g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        k = (r['company_id'], str(r['reference_date'])[:10])
        g.setdefault(k, {})[r['variable']] = r
        if r['value'] is None: continue
        rt = pi.current_route(r, k[1])
        f = r['formula'] if not str(r['formula']).startswith('mapped:') else 'mapped:*'
        cnt[(f, rt, r.get('evidence_class'))] += 1
for (f, rt, ev), n in sorted(cnt.items(), key=lambda x: -x[1]): print(f'{n:7d}  {f}  rota={rt}  ev={ev}')
print('--- valor provado (documented_value_across_presentation_break) e o que o módulo faz')
m = pl.read_csv(mod, infer_schema_length=0)
for k, rows in sorted(g.items()):
    pv = [n for n in nomes if rows[n].get('formula') == 'documented_value_across_presentation_break' and rows[n]['value'] is not None]
    if not pv: continue
    copia = {n: dict(r) for n, r in rows.items()}
    ch = dre_route.apply(k[0], k[1], copia, S, 'x')
    herdou = [n for n in nomes if n not in pv and copia[n].get('evidence_class') == 'documented_value_read_by_person' and rows[n].get('evidence_class') != 'documented_value_read_by_person']
    print(k, 'provadas', pv, 'rota_atual', [pi.current_route(rows[n], k[1]) for n in pv], 'mudancas', [(c['variable'], c['previous_value'], c['value']) for c in ch], 'herdaram_evidencia_de_pessoa', herdou)
