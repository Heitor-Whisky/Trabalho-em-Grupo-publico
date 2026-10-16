import json, sys
import polars as pl

ROOT = 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/'
HEX = set('0123456789abcdef')


def ids_in(o, acc):
    if isinstance(o, dict):
        for v in o.values():
            ids_in(v, acc)
    elif isinstance(o, list):
        for v in o:
            ids_in(v, acc)
    elif isinstance(o, str) and len(o) == 64 and set(o) <= HEX:
        acc.add(o)
    return acc


def find(o, key, path='', out=None):
    if out is None:
        out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                out.append((path, v))
            find(v, key, path + '/' + k, out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            find(v, key, path + f'[{i}]', out)
    return out


def main(cid, ref, var='net_income_total_ttm'):
    x = pl.scan_parquet(ROOT + f'data/audits/v10g_20261003/pit/reintegrado/partitions/{cid}.parquet').filter(
        (pl.col('reference_date') == ref) & (pl.col('variable') == var)).collect()
    j = json.loads(x['calculation_json'][0])
    print('=====', cid, ref, var, x['status'][0], list(x['reasons'][0]), 'comparison', j.get('comparison'))
    for rk in ['reported_route', 'accumulated_route', 'quarter_sum_route']:
        if rk in j:
            print(rk, j[rk].get('value'), j[rk].get('reasons'))
    ids = ids_in(j, set())
    out = []
    for f in ['current', 'legacy', 'basic']:
        out.append(pl.scan_parquet(ROOT + f'data/audits/v10g_20261003/{f}_candidate_accounts_v10g.parquet').filter(
            pl.col('canonical_id').is_in(list(ids))).select(
            ['canonical_id', 'document_key', 'filing_date', 'statement_type', 'consolidated', 'account_code', 'start_date', 'end_date',
             'quality_status', 'analytic_value']).collect())
    acc = pl.concat(out).unique('canonical_id')
    ctr = pl.scan_parquet(ROOT + 'data/audits/v10g_20261003/account_controls_reviewed_v5.parquet').filter(
        pl.col('canonical_id').is_in(list(ids))).collect()
    ctrd = {r['canonical_id']: r['treatment_timeline'] for r in ctr.iter_rows(named=True)}
    acc = acc.with_columns(pl.col('canonical_id').map_elements(lambda c: (ctrd.get(c) or '')[:160], return_dtype=pl.String).alias('ctrl'))
    with pl.Config(tbl_rows=200, fmt_str_lengths=170, tbl_width_chars=400):
        print(acc.with_columns(pl.col('canonical_id').str.slice(0, 8)).sort(['account_code', 'start_date', 'end_date', 'filing_date']))
    for key in ['period_reconciliation_conflicts', 'restricted_context_origins', 'revisions', 'continuity_not_applied',
                'rejected_derivation_reason', 'operand_revisions']:
        for p, v in find(j, key):
            if v:
                print(key, p[:100], json.dumps(v, ensure_ascii=False)[:600])
    for p, v in find(j, 'precision_comparisons'):
        bad = [c for c in v if not c.get('accepted')]
        if bad:
            print('precision_fail', p[:80], [(c['difference'], [o[:8] for o in c['origins']]) for c in bad][:6])


if __name__ == '__main__':
    main(*sys.argv[1:])
