"""Segunda conferência: confirma os casos pedidos (valor provado fixo, 022179 sem herança, 014311 em S com os próprios documentos) e conta,
na trilha inteira, as células que o módulo leva para S sem componentes dos trimestres aceitos (ficam com os metadados antigos)."""
import json, sys
from collections import Counter
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra = sys.argv[1:3]
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
nomes = list(S['accounts']) + list(S['companions']) + list(S['followers'])
cols = [c for c in ['company_id','reference_date','variable','value','value_decimal','formula','calculation_route','calculation_json','evidence_class','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date','hypothesis_dependent','hypotheses_json','pending_checks','result_available_from','result_known_at_observation_cutoff','accepted_series_source_scopes','unit'] if c in pq.ParquetFile(trilha).schema_arrow.names]
g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        g.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r
casos = [('BR_CVM_011207','2013-09-30'),('BR_CVM_022012','2013-09-30'),('BR_CVM_022012','2018-09-30'),('BR_CVM_024392','2024-03-31'),
         ('BR_CVM_024392','2024-06-30'),('BR_CVM_024392','2024-09-30'),('BR_CVM_022179','2014-09-30'),('BR_CVM_024392','2025-03-31'),
         ('BR_CVM_024392','2025-06-30'),('BR_CVM_024392','2026-03-31'),('BR_CVM_024392','2026-06-30'),('BR_CVM_014311','2019-06-30')]
s_sem_comp, s_total, herda_pessoa = Counter(), 0, []
for k, rows in sorted(g.items()):
    copia = {n: dict(r) for n, r in rows.items()}
    ch = dre_route.apply(k[0], k[1], copia, S, 'x')
    mudou = {c['variable'] for c in ch}
    for n in nomes:
        if copia[n].get('formula') == pi.ROUTE_NAMES['S'] and rows[n].get('formula') != pi.ROUTE_NAMES['S'] and copia[n].get('value') is not None:
            s_total += 1
            comp = (json.loads(copia[n].get('calculation_json') or '{}').get('accepted_quarters_candidate') or {}).get('components') or []
            if not comp:
                s_sem_comp[n] += 1
        if copia[n].get('evidence_class') == 'documented_value_read_by_person' and rows[n].get('evidence_class') != 'documented_value_read_by_person':
            herda_pessoa.append((k, n))
    if k in casos:
        print('=' * 10, k, 'mudanças:', [(c['variable'], c['previous_value'], c['value']) for c in ch])
        for n in nomes:
            a, d = rows[n], copia[n]
            if a.get('formula') != d.get('formula') or a.get('value') != d.get('value') or a.get('formula') == 'documented_value_across_presentation_break':
                print(f"   {n:24s} {a.get('value')} -> {d.get('value')} | {a.get('formula')} -> {d.get('formula')} | ev {a.get('evidence_class')} -> {d.get('evidence_class')}")
                print(f"      docs antes {a.get('component_documents')}\n      docs depois {d.get('component_documents')}")
print('células levadas para S:', s_total, '; sem componentes dos trimestres aceitos (ficam com os metadados antigos):', dict(s_sem_comp))
print('células que passam a ter evidence_class de pessoa sem ter antes:', len(herda_pessoa), herda_pessoa[:10])
