"""Read-only source catalog, isolated public API/export regression with real GPA rows."""
import argparse,json,sys
from pathlib import Path
import polars as pl
REPO=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REPO))
from marketdata.api import MarketData
from marketdata.config import AppConfig,StorageConfig
from marketdata.services.export_service import ExportService
from marketdata.utils.files import compute_file_sha256
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
cid='BR_CVM_014826';out=a.output;root=out/'public_GPA';root.mkdir(parents=True,exist_ok=True)
cfg=AppConfig(storage=StorageConfig(base_dir=root,raw_dir=root/'raw',bronze_dir=root/'bronze',silver_dir=root/'silver',gold_dir=root/'gold',database_path=root/'catalog.duckdb',logs_dir=root/'logs'))
cfg.ensure_directories();original=MarketData();hashes={}
try:
    for name in ['companies','securities']:
        path=original.config.storage.silver_dir/f'{name}.parquet';hashes[str(path)]=compute_file_sha256(path)
        original.query(f'SELECT * FROM {name} WHERE company_id=?',[cid]).data.write_parquet(cfg.storage.silver_dir/f'{name}.parquet')
finally:original.close()
history=pl.read_parquet(out/'GPA_complete_local_input.parquet')
sample=pl.read_parquet(REPO/'data/audits/comparacao_publica_20260917/our_parser_rows.parquet').filter(pl.col('company_id')==cid)
results=[]
for label,data in [('limited',sample),('complete_local',history)]:
    data.write_parquet(cfg.storage.silver_dir/'financial_statements.parquet')
    md=MarketData(config=cfg)
    try:
        api=md.income_statement(cid,frequency='quarterly',as_of_date='2023-02-27').data
        target=api.filter((pl.col('reference_date')=='2022-12-31')&(pl.col('account_code')=='3.01'))
        assert target.height==1 and target['selected_value'][0] is None
        api.write_parquet(out/f'GPA_public_api_{label}.parquet')
        export=ExportService(market_data=md).export_statements_multi(start_year=2022,end_year=2022,frequency='quarterly',statement_types=['DRE'])['DRE']
        export=pl.from_pandas(export)
        exported=export.filter((pl.col('reference_date')=='2022-12-31')&(pl.col('account_code')=='3.01'))
        assert exported.height==1 and exported['selected_value'][0] is None
        export.write_parquet(out/f'GPA_public_export_{label}.parquet')
        results.append({'context':label,'api_as_of':'2023-02-27','export_version_mode':'latest',
            'api_target':target.select('selected_value','transformation','accounting_basis_evidence').to_dicts(),
            'export_target':exported.select('selected_value','transformation').to_dicts()})
    finally:md.close()
for f,h in hashes.items():assert compute_file_sha256(Path(f))==h
(out/'GPA_public_routes.json').write_text(json.dumps({'results':results,'catalog_hashes':hashes,'catalog_unchanged':True},indent=2),encoding='utf8')
print('Public GPA API and ExportService passed with limited and complete local context')
