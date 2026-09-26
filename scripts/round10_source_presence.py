"""Distinguish absent consolidated statements in stored CSV data from unmapped accounts."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.quarterly_research import document_key_expr
root=Path('data/research/round10')
parts=[]
for path in sorted(Path('data/research/round5/accounting_released').glob('*.parquet')):
    part=(pl.scan_parquet(path).filter(pl.col('consolidated')&(pl.col('end_date')==pl.col('reference_date')))
          .with_columns(document_key_expr()).group_by('document_key').agg(pl.col('statement_type').unique().sort().alias('statements')).collect())
    parts.append(part)
presence=pl.concat(parts).group_by('document_key').agg(pl.col('statements').list.explode(keep_nulls=False,empty_as_null=False).unique().sort())
presence.write_parquet(root/'raw_statement_presence.parquet')
base=pl.read_parquet('data/research/round9/analytics/full_fundamentals.parquet',columns=['company_id','reference_date','observation_document','variable','value'])
targets={'ebitda':['DRE','DVA'],'ebitda_margin':['DRE','DVA'],'net_debt_ebitda':['DRE','DVA','BPA','BPP'],
         'capex':['DFC'],'fcf':['DFC'],'roic':['DRE','BPA','BPP'],'roic_proxy':['DRE','BPA','BPP']}
rows=[]
for r in base.filter(pl.col('variable').is_in(targets)&pl.col('value').is_null()).join(presence,left_on='observation_document',right_on='document_key',how='left').to_dicts():
    statements=set(r['statements'] or [])
    missing=[s for s in targets[r['variable']] if not (statements&{'DFC_MI','DFC_MD'} if s=='DFC' else s in statements)]
    if missing:rows.append({k:r[k] for k in ['company_id','reference_date','observation_document','variable']}|dict(missing_statements=';'.join(missing),
        finding='Absent in consolidated rows of pinned original document in stored source; not a claim about all public disclosures'))
frame=pl.DataFrame(rows);frame.write_csv(root/'baseline_source_absence.csv')
frame.group_by('variable','missing_statements').len().sort('variable','len',descending=[False,True]).write_csv(root/'baseline_source_absence_summary.csv')
print(json.dumps(dict(missing_observation_variable_pairs=frame.height,observations=frame.select('company_id','reference_date').unique().height)))
