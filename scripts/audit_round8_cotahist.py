"""Inspect existing/fresh annual files and three predeclared monthly controls."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from marketdata.services.cotahist_audit import audit,compare_records,compare_fields
from marketdata.services.quarterly_research import dump

root=Path('data/research/round8');manifest=json.loads(Path('data/research/round3/manifest.json').read_text(encoding='utf8'))
reports=[]
for year in [2023,2024,2025]:
    report=audit(manifest['files'][f'b3_{year}']['path'],duplicates=True);report['label']=f'frozen_{year}';reports.append(report)
    dump(root/f'cotahist_frozen_{year}.json',report);print(report['label'],report['physical_records'],report['record_types'],report['duplicate_detail_records'],flush=True)
fresh=root/'sources/COTAHIST_A2025.ZIP'
if fresh.exists():
    report=audit(fresh,duplicates=True);report['label']='fresh_2025';reports.append(report);dump(root/'cotahist_fresh_2025.json',report)
    old=reports[-2];dump(root/'annual_comparison.json',dict(bytes_equal=old['zip_sha256']==report['zip_sha256'],text_equal=old['uncompressed_sha256']==report['uncompressed_sha256'],details_equal=old['details_ordered_sha256']==report['details_ordered_sha256']))
comparisons=[];field_comparisons=[]
for month in json.loads((root/'scope_v1.json').read_text(encoding='utf8'))['cotahist_samples']:
    path=root/'sources'/f'COTAHIST_M{month}.ZIP'
    if path.exists():
        report=audit(path);report['label']='monthly_'+month;reports.append(report);dump(root/f'cotahist_monthly_{month}.json',report)
        comparisons.append(compare_records(manifest['files']['b3_2025']['path'],path));print('Monthly',month,comparisons[-1]['equal'],flush=True)
        field_comparisons.append(compare_fields(manifest['files']['b3_2025']['path'],path))
dump(root/'cotahist_audits.json',reports);dump(root/'monthly_comparisons.json',comparisons)
dump(root/'monthly_field_comparisons.json',field_comparisons)
