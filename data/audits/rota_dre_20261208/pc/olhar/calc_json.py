"""Imprime o calculation_json (seleção do motor: comparison, rotas e operandos; candidato dos trimestres aceitos) de células escolhidas."""
import json, sys
import polars as pl, pyarrow.parquet as pq
from marketdata.services.accepted_quarters import _ttm_selection
trilha = sys.argv[1]
alvos = {tuple(a.split('@')) for a in sys.argv[2:]}  # cia@data@variavel
cias = {a[0] for a in alvos}
for lote in pq.ParquetFile(trilha).iter_batches(columns=['company_id', 'reference_date', 'variable', 'value', 'formula', 'calculation_json'], batch_size=20000):
    t = pl.from_arrow(lote).filter(pl.col('company_id').is_in(sorted(cias)))
    for r in t.iter_rows(named=True):
        k = (r['company_id'], str(r['reference_date'])[:10], r['variable'])
        if k not in alvos: continue
        c = json.loads(r['calculation_json'] or '{}')
        sel = _ttm_selection(c, k[1])
        print('=' * 10, k, 'valor', r['value'], r['formula'])
        print(json.dumps({'selecao': sel, 'aceitos': c.get('accepted_quarters_candidate')}, ensure_ascii=False, indent=1, default=str)[:9000])
