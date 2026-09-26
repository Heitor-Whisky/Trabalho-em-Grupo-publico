"""Offline evidence: full local GPA context, CVM content and Yahoo legacy exports."""
from pathlib import Path
import argparse,json,sys
import polars as pl

REPO=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args();sys.path.insert(0,str(REPO))
from marketdata.utils.files import compute_file_sha256
from marketdata.sources.cvm.validation import validate_cvm_package
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.services.extraction_service import ExtractionService,ExtractionRequest,ExtractionBundle
from marketdata.analytics.statements import select_periods

audit=REPO/'data/audits/comparacao_publica_20260917';out=a.output;out.mkdir(parents=True,exist_ok=True)
checks=[];hashes={};parsed_samples=[]
for source in json.loads((audit/'sample_inputs.json').read_text(encoding='utf8')):
    path=audit/source['sample'];hashes[str(path)]=compute_file_sha256(path)
    report=validate_cvm_package(path)
    parsed=FinancialStatementsParser().parse(path)
    parsed_samples.append(parsed)
    assert parsed.height==source['parsed_rows'],path
    checks.append({'path':str(path),'scope':'preserved real source subset','validation':report,'parsed_rows':parsed.height})
before=pl.read_parquet(audit/'our_parser_rows.parquet')
after=pl.concat(parsed_samples,how='diagonal_relaxed')
keys=['source_file','source_csv','source_row']
for f in [before,after]:assert f.select(keys).unique().height==f.height
compare=before.select(*keys,pl.col('value').alias('original_before'),pl.col('value_normalized').alias('normalized_before')).join(
    after.select(*keys,pl.col('value').alias('original_after'),pl.col('value_normalized').alias('normalized_after')),on=keys,validate='1:1')
assert compare.height==before.height==after.height
assert compare.filter(~pl.col('original_before').eq_missing(pl.col('original_after'))|~pl.col('normalized_before').eq_missing(pl.col('normalized_after'))).is_empty()
compare.write_parquet(out/'reported_accounts_before_after.parquet')
# Two whole official local archives check historical and modern optional schemas.
for path in [REPO/'data/research/round3/raw/itr_cia_aberta_2011.zip',REPO/'data/raw/cvm/dfp/dfp_cia_aberta_2023.zip']:
    hashes[str(path)]=compute_file_sha256(path)
    checks.append({'path':str(path),'scope':'whole local official archive, validation only','validation':validate_cvm_package(path)})
(out/'real_cvm_validation.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
bundle=ExtractionService(out/'cvm_service',[audit/'samples']).run(ExtractionRequest(source='cvm',
    identifiers=['005410'],start='2023-01-01',end='2023-12-31',documents=['dfp']),offline=True)
assert bundle.tables['statements'].height==2116
(out/'real_WEG_reported_export.zip').write_bytes(bundle.export_bytes())
# All available local annual partitions, not merely the three-year audit sample.
paths=sorted((REPO/'data/research/round3/full/demonstracoes').glob('*.parquet'))
frames=[]
for path in paths:
    hashes[str(path)]=compute_file_sha256(path)
    frames.append(pl.scan_parquet(path).filter(pl.col('company_id')=='BR_CVM_014826').collect())
history=pl.concat(frames,how='diagonal_relaxed')
history.write_parquet(out/'GPA_complete_local_input.parquet')
result=select_periods(history,'quarterly')
result.write_parquet(out/'GPA_complete_local_after.parquet')
target=result.filter((pl.col('reference_date')=='2022-12-31')&(pl.col('account_code')=='3.01')&pl.col('consolidated'))
assert target.height==1 and target['selected_value'][0] is None
(out/'GPA_complete_context.json').write_text(json.dumps({'partitions':len(paths),'rows':history.height,
    'first_reference':str(history['reference_date'].min()),'last_reference':str(history['reference_date'].max()),
    'target':target.select('reference_date','selected_value','value_ytd','prev_value','transformation','accounting_basis_evidence').to_dicts()},indent=2,default=str),encoding='utf8')
# Legacy snapshots consulted by the comparative audit, no new network access.
probes=json.loads((audit/'operational_probes.json').read_text(encoding='utf8'))
snapshots=[]
for probe in probes:
    path=probe.get('path')
    if path and (Path(path)/'manifest.json').is_file():snapshots.append(Path(path))
for path in sorted(set(snapshots)):
    manifest=json.loads((path/'manifest.json').read_text(encoding='utf8'))
    if manifest.get('query',{}).get('source')!='yahoo':continue
    for f in path.glob('*'):
        if f.is_file():hashes[str(f)]=compute_file_sha256(f)
    legacy=ExtractionBundle.load(path)
    legacy.tables['price_diagnostics'].write_parquet(out/f'yahoo_{path.name}_diagnostics.parquet')
    legacy.tables['price_quality_summary'].write_csv(out/f'yahoo_{path.name}_quality.csv')
for path,digest in hashes.items():assert compute_file_sha256(Path(path))==digest,path
(out/'real_routes_manifest.json').write_text(json.dumps({'inputs':hashes,'inputs_unchanged':True,
    'downloads':False,'cvm_service_snapshot':str(bundle.path),'cvm_coverage':bundle.tables['coverage'].to_dicts()},indent=2),encoding='utf8')
print('Real offline routes verified',bundle.tables['coverage'],target.select('selected_value','transformation'))
