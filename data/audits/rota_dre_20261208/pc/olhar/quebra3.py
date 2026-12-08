"""Terceira conferência: nas linhas cuja receita (ou outra conta) veio do acumulado por regra, o que o módulo muda, por variável e tipo;
e os metadados das seguidoras (controladores, round7__) nessas linhas. Só leitura, em memória."""
import json, sys
from collections import Counter
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra, dif_p = sys.argv[1:4]
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
NOMES = list(S['accounts']) + list(S['companions']); nomes = NOMES + list(S['followers'])
TOL_U, TOL_R = float(S['tolerance_units']), float(S['tolerance_relative'])
cols = [c for c in ['company_id','reference_date','variable','value','value_decimal','formula','calculation_route','calculation_json','evidence_class','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date'] if c in pq.ParquetFile(trilha).schema_arrow.names]
g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        g.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r
c3 = set(pl.read_csv(dif_p, infer_schema_length=None).filter(pl.col('causa') == 3).select('company_id', 'reference_date').unique().iter_rows())
def tipo(a, b):
    if a is None and b is None: return None
    if a is None: return 'ganha_valor'
    if b is None: return 'vira_na'
    if a == b: return None
    return 'muda_material' if abs(a-b) > TOL_U and abs(a-b) > TOL_R*max(abs(a), abs(b)) else 'muda_arredondamento'
regra_linhas = {k for k, rows in g.items() if any(rows[n].get('value') is not None and rows[n].get('formula') in pi.ACCUMULATED_FORMULAS for n in NOMES)}
receita_quebra = {k for k in regra_linhas if g[k]['revenue_ttm'].get('formula') == 'accumulated_route_across_presentation_break'}
print('linhas com célula no acumulado por regra:', len(regra_linhas), '; com a receita da quebra:', len(receita_quebra))
print('contas no acumulado por regra:', Counter(n for k in regra_linhas for n in NOMES if g[k][n].get('value') is not None and g[k][n].get('formula') in pi.ACCUMULATED_FORMULAS))
for nome, conj in (('151 (causa 3 da segunda)', None), ('161 receita da quebra', receita_quebra), ('todas por regra', regra_linhas)):
    if conj is None:
        conj = set(pl.read_csv(sys.argv[4], infer_schema_length=None).filter(pl.col('causa') == 3).select('company_id', 'reference_date').unique().iter_rows())
    cnt, na_linhas, decis, seg = Counter(), 0, Counter(), Counter()
    for k in sorted(conj):
        rows = g[k]; d = {n: dict(r) for n, r in rows.items()}
        dre_route.apply(k[0], k[1], d, S, 'x')
        nota = next((json.loads(d[n].get('calculation_json') or '{}').get(dre_route.KEY) for n in nomes if (json.loads(d[n].get('calculation_json') or '{}').get(dre_route.KEY) or {}).get('decision') in ('common_route', 'no_common_route_na')), None) or {}
        decis[str(nota.get('decision')) + ':' + str(nota.get('route'))] += 1
        na_linhas += nota.get('decision') == 'no_common_route_na'
        for n in nomes:
            t = tipo(rows[n].get('value'), d[n].get('value'))
            if t: cnt[(n, t)] += 1
        for f in S['followers']:
            seg[(f, rows[f].get('formula'), d[f].get('formula'), 'aviso_excecao' if dre_route.EXCEPTION in (d[S['followers'][f]].get('calculation_warnings') or []) else '')] += 1
    print('=' * 6, nome, len(conj), 'linhas; NA sem rota comum:', na_linhas)
    print('   decisões:', dict(decis))
    print('   mudanças por variável e tipo:', dict(sorted(cnt.items())))
    print('   seguidoras (fórmula antes -> depois, aviso no líder):')
    for x, n in sorted(seg.items(), key=lambda x: -x[1])[:12]: print('     ', n, x)
k = ('BR_CVM_004448', '2025-06-30'); d = {n: dict(r) for n, r in g[k].items()}; dre_route.apply(k[0], k[1], d, S, 'x')
print('004448 2025-06:', {n: (g[k][n].get('value'), d[n].get('value'), d[n].get('formula'), dre_route.EXCEPTION in (d[n].get('calculation_warnings') or [])) for n in nomes})
