"""Re-execute frozen analytical selection and verify checkpoint idempotence."""
from pathlib import Path
import json,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from marketdata.utils.files import compute_file_sha256
root=Path('data/research/round10');target=root/'analytics/full_fundamentals.parquet'
before=compute_file_sha256(target)
companies={p.name:compute_file_sha256(p) for p in (root/'analytics/companies').glob('*.parquet')}
with (root/'resume.log').open('w',encoding='utf8') as log:
    subprocess.run([sys.executable,'-B','-m','marketdata.services.research_conventions',str(root/'research_config_v1.json')],stdout=log,stderr=subprocess.STDOUT,check=True)
state=json.loads((root/'analytics/manifest.json').read_text())
after=compute_file_sha256(target)
result=dict(reused_partitions=state['full']['reused_partitions'],unchanged_output=before==after,before_sha256=before,after_sha256=after,
    unchanged_company_partitions=all(compute_file_sha256(root/'analytics/companies'/name)==sha for name,sha in companies.items()),
    company_partitions=len(companies))
assert result['unchanged_output'] and result['unchanged_company_partitions'] and result['reused_partitions']==state['full']['companies']
(root/'resume_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result))
