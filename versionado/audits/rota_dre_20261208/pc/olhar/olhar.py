"""Imprime, para pares companhia × data, cada célula da DRE: valor, fórmula, rota atual, candidatos e o registro do módulo depois de aplicado numa cópia."""
import json, sys
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra = sys.argv[1], sys.argv[2]
pares = {tuple(p.split('@')) for p in sys.argv[3:]}
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
nomes = list(S['accounts']) + list(S['companions']) + list(S['followers'])
cols = ['company_id','reference_date','variable','value','value_decimal','formula','calculation_json','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date']
cols = [c for c in cols if c in pq.ParquetFile(trilha).schema_arrow.names]
g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        k = (r['company_id'], str(r['reference_date'])[:10])
        if k in pares: g.setdefault(k, {})[r['variable']] = r
for k, rows in sorted(g.items()):
    fim = k[1]
    print('=' * 20, k)
    for n in nomes:
        r = rows[n]
        c = json.loads(r.get('calculation_json') or '{}')
        print(f"  {n:26s} v={r['value']!s:>16s} rota={pi.current_route(r, fim)} formula={r['formula']} reasons={r['reasons']}")
        print(f"      cand_mod={ {a:str(b[0]) for a,b in dre_route._candidates(r, fim).items()} } cand_pi={ {a:str(b[0]) for a,b in pi.candidates(r, fim).items()} }")
        sel = None
        try:
            from marketdata.services.accepted_quarters import _ttm_selection
            sel = _ttm_selection(c, fim)
        except Exception as e:
            sel = repr(e)
        if isinstance(sel, dict):
            print('      sel:', {kk: ({'value': vv.get('value'), 'reasons': vv.get('reasons')} if isinstance(vv, dict) else vv) for kk, vv in sel.items() if kk in ('selected_route','reported_route','accumulated_route','quarter_sum_route')})
        acc = c.get('accepted_quarters_candidate')
        if acc: print('      aceitos:', {kk: acc.get(kk) for kk in ('value_decimal','blockers','decision')})
    copia = {n: dict(r) for n, r in rows.items()}
    ch = dre_route.apply(k[0], fim, copia, S, 'x')
    for m in ch: print('  MUDA', m['variable'], m['previous_value'], '->', m['value'])
    for n in nomes:
        nt = json.loads(copia[n].get('calculation_json') or '{}').get(dre_route.KEY)
        if nt: print('  NOTA', n, json.dumps({x: nt.get(x) for x in ('decision','route','tried','previous_routes','fixed','without_valid_route','follower')}, ensure_ascii=False)); break
