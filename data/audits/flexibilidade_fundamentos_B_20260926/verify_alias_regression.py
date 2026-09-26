from pathlib import Path
import json
import polars as pl
from marketdata.services.quarterly_research import QuarterlyResearch
O=Path(__file__).parent
cfg=json.loads((O/'run.json').read_text('utf8'))
company='BR_CVM_021393'
rows=pl.scan_parquet(cfg['stages'][0]['accounts']).filter(pl.col('company_id')==company).collect().to_dicts()
docs=pl.scan_parquet(cfg['documents']).filter(pl.col('company_id')==company).collect().to_dicts()
svc=QuarterlyResearch(O/'basic_config.json')
obs=next(r for r in svc.observations(docs) if r['reference_date']=='2021-03-31')
result=svc.transform(rows,docs,obs)
found=[r for r in result if r['variable'] in ['net_income_total_ttm','net_income_owners_ttm']]
assert len(found)==2 and all(r['value']==172060000 for r in found),found
pl.DataFrame(found,infer_schema_length=None).write_parquet(O/'alias_regression_verified.parquet')
print('Existing reviewed equivalence plus configured normalization: both historical TTM values preserved',flush=True)
