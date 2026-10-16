import sys, json, polars as pl
cid, docid = sys.argv[1], sys.argv[2]
cons = sys.argv[3] == 'true' if len(sys.argv) > 3 else None
fr = []
for st in ('current', 'legacy', 'basic'):
    fr.append(pl.scan_parquet(f'data/audits/v10g_20261003/{st}_candidate_accounts_v10g.parquet').filter(
        (pl.col('company_id') == cid) & (pl.col('document_key').str.ends_with('|' + docid)) & (pl.col('statement_type') == 'DRE')).select(
        ['canonical_id', 'consolidated', 'account_code', 'account_name', 'start_date', 'end_date', 'scale', 'value_original_canonical', 'analytic_value', 'quality_status']).collect())
c = pl.concat(fr).unique('canonical_id', keep='first')
if cons is not None:
    c = c.filter(pl.col('consolidated') == cons)
ctl = pl.scan_parquet('data/audits/v10g_20261003/account_controls_reviewed_v5.parquet').filter(pl.col('canonical_id').is_in(c['canonical_id'].to_list())).collect()
c = c.join(ctl.select(['canonical_id', 'treatment_timeline']), on='canonical_id', how='left')
c = c.filter(pl.col('account_code').str.count_matches(r'\.') <= int(sys.argv[4]) if len(sys.argv) > 4 else pl.lit(True))
for r in c.sort(['consolidated', 'start_date', 'end_date', 'account_code']).iter_rows(named=True):
    tl = json.loads(r['treatment_timeline']) if r['treatment_timeline'] else []
    last = tl[-1] if tl else {}
    print(str(r['consolidated'])[0], r['start_date'], r['end_date'], r['account_code'].ljust(9), (r['account_name'] or '')[:45].ljust(45), r['scale'], r['value_original_canonical'], '|', last.get('quality_status'), last.get('control_restrictions'), last.get('applied_rule_ids'))
