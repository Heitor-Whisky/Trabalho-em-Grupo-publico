"""Expose original source windows behind newly detected DVA/DFC disagreements."""
from pathlib import Path
import json
import polars as pl
from marketdata.analytics.account_labels import label_matches
from marketdata.analytics.knowledge_quarters import quarter_end

O=Path(__file__).parent
K=['company_id','reference_date','variable']
changes=pl.read_parquet(O/'comparacao_celulas.parquet').filter(
    (pl.col('change')=='Restringida') & pl.col('variable').is_in(['dda_income_quarter','dda_income_ttm']))
rules=json.loads((O/'current_dictionary.json').read_text('utf8'))['components']
source=pl.scan_parquet(O/'current_projection/candidate_accounts.parquet').filter(
    pl.col('company_id').is_in(changes['company_id'].unique().to_list()) & pl.col('consolidated')).collect().to_dicts()
evidence=[]
for obs in changes.to_dicts():
    for lag in range(4 if obs['variable'].endswith('_ttm') else 1):
        end=quarter_end(obs['reference_date'],-lag)
        for concept in ['dda_dva','dda_dfc_candidate','dda_rou_candidate']:
            rule=rules[concept]
            rows=[r for r in source if r['company_id']==obs['company_id']
                  and r['filing_date']<=obs['knowledge_date']
                  and r['start_date']==end[:4]+'-01-01' and r['end_date']==end
                  and r['statement_type'] in rule['statements']
                  and label_matches(r['account_name'],rule['names'],rule)
                  and (not rule.get('code') or r['account_code']==rule['code'])
                  and (not rule.get('prefix') or r['account_code'].startswith(rule['prefix']))]
            if end==obs['reference_date']:
                rows=[r for r in rows if r['document_key']==obs['observation_document']]
            if rows:
                rank=max((r['filing_date'],r['reference_date']) for r in rows)
                rows=[r for r in rows if (r['filing_date'],r['reference_date'])==rank]
            for r in rows:
                evidence.append({**{k:obs[k] for k in K},'knowledge_date':obs['knowledge_date'],
                    'candidate_concept':concept,'candidate_window_end':end,
                    'normalized_candidate':r['analytic_value']*rule.get('sign',1) if r['analytic_value'] is not None else None,
                    'sign_rule':rule.get('sign',1),**{'source_'+k:v for k,v in r.items()}})
frame=pl.DataFrame(evidence,infer_schema_length=None)
frame.write_parquet(O/'new_DDA_restrictions_source_windows.parquet')
frame.write_csv(O/'new_DDA_restrictions_source_windows.csv')
summary={'restricted_DDA_cells':changes.height,'companies':changes['company_id'].n_unique(),
         'source_candidates':frame.height,'after_cutoff':frame.filter(pl.col('source_filing_date')>pl.col('knowledge_date')).height,
         'scope':'Original same-window DVA/DFC candidates; no economic equivalence inferred from arithmetic.'}
assert summary['after_cutoff']==0
(O/'new_DDA_restrictions_source_summary.json').write_text(json.dumps(summary,indent=2),'utf8')
print(summary)
