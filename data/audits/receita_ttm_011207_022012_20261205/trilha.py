"""Extrato só de leitura da trilha da revenue_ttm nas células vazias pela trava de quebra (011207, 022012), nas duas visões.
Uso: python -I trilha.py <pasta da rodada (C:/motor_execucoes/vivo_rodada3)> <csv de saída>.
Linhas: o candidato da série aceita de trimestres (accepted_quarters_candidate, com bloqueios, alertas e os quatro trimestres), o resultado de cada rota (valor_rota) e cada conta usada por uma rota (soma dos quatro trimestres, rota do acumulado, derivação rejeitada), com documento, escopo, período e valor, unida às entradas pela canonical_id."""
import json, sys
from pathlib import Path
import polars as pl
R, OUT = Path(sys.argv[1]), Path(sys.argv[2])
CELLS = {('BR_CVM_011207', '2011-09-30'), ('BR_CVM_011207', '2013-09-30'), ('BR_CVM_022012', '2013-09-30'),
         ('BR_CVM_022012', '2018-09-30'), ('BR_CVM_022012', '2019-06-30')}
VIEWS = {'pit': ('pit/reintegrado/analytical_long.parquet', 'insumos/current_candidate_accounts_v17.parquet'),
         'reapresentada': ('restated/reintegrado/analytical_long.parquet', 'insumos/current_candidate_accounts_v17_reapresentado.parquet')}
ROUTE_KEYS = ('reported_route', 'quarter_sum_route', 'accumulated_route', 'original_route', 'selected_route', 'rejected_derivation', 'reported', 'derived')
def walk(node, path, out, routes):
    if isinstance(node, dict):
        if path and path[-1].endswith('_route') and 'origins' in node:
            routes.append(('/'.join(path), node.get('value'), '|'.join(node.get('reasons') or []), node.get('formula')))
        vals = {c.get('canonical_id'): (c.get('analytic_value'), c.get('available_date')) for c in node.get('account_controls') or []}
        for cid in node.get('equivalent_candidates') or []:
            out.append((path, cid, *vals.get(cid, (None, None))))
        for cid, (v, d) in vals.items():
            if cid not in (node.get('equivalent_candidates') or []):
                out.append((path, cid, v, d))
        for k, v in node.items():
            if k in ('account_controls', 'equivalent_candidates', 'description_equivalence', 'origins', 'accepted_quarters_candidate'):
                continue
            walk(v, path + [k] if k in ROUTE_KEYS else path, out, routes)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, path + [f'[{i}]'] if path and path[-1] == 'quarter_sum_route' else path, out, routes)
rows = []
for view, (alp, accp) in VIEWS.items():
    al = (pl.scan_parquet(R / alp).filter(pl.col('variable') == 'revenue_ttm')
          .filter(pl.struct(['company_id', 'reference_date']).map_elements(lambda s: (s['company_id'], str(s['reference_date'])) in CELLS, return_dtype=pl.Boolean))
          .select('company_id', 'reference_date', 'consolidated', 'requested_consolidated', 'source_consolidated', 'status', 'value', 'reasons', 'knowledge_date', 'observation_document', 'calculation_json').collect())
    acc = pl.read_parquet(R / accp, columns=['canonical_id', 'analytic_value', 'company_id', 'consolidated', 'document_type', 'reference_date', 'filing_version', 'document_id', 'filing_date', 'start_date', 'end_date', 'account_code'])
    accd = {r['canonical_id']: r for r in acc.filter(pl.col('company_id').is_in(['BR_CVM_011207', 'BR_CVM_022012'])).iter_rows(named=True)}
    for r in al.iter_rows(named=True):
        base = {'visao': view, 'company_id': r['company_id'], 'reference_date': str(r['reference_date']), 'consolidated_alvo': r['consolidated'],
                'requested_consolidated': r['requested_consolidated'], 'source_consolidated': r['source_consolidated'], 'status': r['status'],
                'valor_celula': r['value'], 'reasons': '|'.join(r['reasons'] or []), 'knowledge_date': str(r['knowledge_date']), 'observation_document': r['observation_document']}
        out, routes = [], []
        walk(json.loads(r['calculation_json'] or '{}'), [], out, routes)
        cand = json.loads(r['calculation_json'] or '{}').get('accepted_quarters_candidate')
        if cand:
            rows.append({**base, 'rota': 'accepted_quarters_candidate', 'valor_rota': float(cand['value_decimal']) if cand.get('value_decimal') else None,
                         'reasons_rota': '|'.join(cand.get('blockers') or []), 'formula_rota': 'alerts=' + '|'.join(cand.get('alerts') or [])})
            for q in cand.get('components') or []:
                rows.append({**base, 'rota': 'accepted_quarters_candidate/componente', 'valor_conta': q.get('value'), 'available_date': q.get('knowledge_date'),
                             'escopo_conta': 'consolidado' if q.get('consolidated') else 'individual', 'document_id': str(q.get('observation_document')),
                             'end_date': str(q.get('reference_date')), 'formula_rota': q.get('calculation_route'), 'canonical_id': '|'.join(q.get('canonical_components') or [])})
        for rp, rv, rr, rf in routes:
            rows.append({**base, 'rota': rp, 'valor_rota': rv, 'reasons_rota': rr, 'formula_rota': rf})
        seen = set()
        for path, cid, val, avail in out:
            key = ('/'.join(path), cid)
            if key in seen: continue
            seen.add(key)
            a = accd.get(cid, {})
            rows.append({**base, 'rota': '/'.join(path), 'canonical_id': cid, 'valor_conta': float(val) if val is not None else (a.get('analytic_value') if a else None), 'available_date': avail,
                         'escopo_conta': ('consolidado' if a.get('consolidated') else 'individual') if a else None,
                         **{k: (str(a.get(k)) if a.get(k) is not None else None) for k in ('document_type', 'document_id', 'filing_version', 'filing_date', 'start_date', 'end_date', 'account_code')}})
        if not out:
            rows.append(base)
pl.DataFrame(rows, infer_schema_length=None).sort('visao', 'company_id', 'reference_date', 'rota').write_csv(OUT)
print(len(rows))
