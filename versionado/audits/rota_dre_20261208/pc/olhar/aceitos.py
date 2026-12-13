"""Imprime os componentes do candidato dos trimestres aceitos (S) de células escolhidas: trimestre, valor, documentos, data de conhecimento."""
import json, sys
import polars as pl, pyarrow.parquet as pq
trilha = sys.argv[1]
alvos = {tuple(a.split('@')) for a in sys.argv[2:]}
for lote in pq.ParquetFile(trilha).iter_batches(columns=['company_id', 'reference_date', 'variable', 'calculation_json'], batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('company_id').is_in(sorted({a[0] for a in alvos}))).iter_rows(named=True):
        k = (r['company_id'], str(r['reference_date'])[:10], r['variable'])
        if k not in alvos: continue
        a = json.loads(r['calculation_json'] or '{}').get('accepted_quarters_candidate') or {}
        print('=' * 8, k, 'S =', a.get('value_decimal'), 'cutoff', a.get('cutoff'), 'decisão', a.get('decision'))
        for p in a.get('components') or []:
            print('   ', {x: p.get(x) for x in p if x not in ('canonical_components',)})
