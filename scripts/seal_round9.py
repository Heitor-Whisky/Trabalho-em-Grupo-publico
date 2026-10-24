"""Verify frozen data, seal outputs excluding the isolated PDF runtime binaries."""
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,subprocess

root=Path('data/research/round9')
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

def main():
 baseline=json.loads(Path('data/research/round8/round7_baseline.json').read_text(encoding='utf8'));checks={}
 for group in ('input_sha256','raw_source_sha256','files_sha256'):
  failures=[]
  for name,expected in baseline[group].items():
   path=Path('data/research/round7')/name if group=='files_sha256' else Path(name)
   if not path.exists() or sha(path)!=expected:failures.append(str(path))
  checks['round7_'+group]=dict(checked=len(baseline[group]),mismatches=failures)
 previous=json.loads(Path('data/research/round8/manifest.json').read_text(encoding='utf8'))
 failures=[name for name,expected in previous['files_sha256'].items() if not (Path('data/research/round8')/name).exists() or sha(Path('data/research/round8')/name)!=expected]
 checks['round8_artifacts']=dict(checked=len(previous['files_sha256']),mismatches=failures)
 (root/'preservation_check.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
 assert not any(c['mismatches'] for c in checks.values()),checks
 status=subprocess.check_output(['git','status','--short'],text=True,encoding='utf8');(root/'git_final.txt').write_text(status,encoding='utf8')
 code=['marketdata/analytics/advanced_indicators.py','marketdata/analytics/knowledge_quarters.py','marketdata/services/advanced_research.py',
       'marketdata/services/analytical_export.py','marketdata/services/quarterly_research.py','marketdata/services/cotahist_audit.py',
       'marketdata/services/liquidity.py','marketdata/services/structured_events.py','ui/app_pages/5_exportacao.py',
       'tests/test_advanced_indicators.py','tests/test_analytical_export.py','tests/test_ui.py','docs/ADVANCED_RESEARCH.md']
 code+= [str(p) for p in Path('scripts').glob('*round9*.py')]
 files={str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file() and 'pdf_env' not in p.parts and p not in (root/'manifest.json',root/'seal_execution.log') and not p.name.endswith('.partial')}
 read=lambda name:json.loads((root/name).read_text(encoding='utf8'))
 manifest=dict(run_id='round9',sealed_at=datetime.now(timezone.utc).isoformat(),git_head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
     git_dirty=bool(status),preservation=checks,config=read('research_config_v1.json'),
     coverage=read('coverage_summary.json'),liquidity=read('liquidity_summary.json'),events=read('event_review_summary.json'),pilot=read('pilot_validation.json'),
     source_download_log='sources/access_log.json',code_sha256={n:sha(n) for n in code},files_sha256=files,
     pdf_runtime=dict(path='pdf_env',pypdfium2='5.13.0',Pillow='12.3.0',official_install_report='pdf_install_report.json',main_environment_modified=False),
     excluded_runtime_binaries='pdf_env; reproducible using pinned official dependencies, not research data',
     limitations=['Principal operating ROIC unavailable; effective total tax approximation exported only as roic_proxy',
       'No annual event window proven sufficient; no final universe returns',
       'Annual COTAHIST trailer inconsistent, contents corroborated against all twelve official monthly controls',
       'Account mapping and temporal compatibility are conservative; absence in analytical projection is not proof of missing raw source'])
 (root/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(dict(sealed_files=len(files),preservation=checks)))

if __name__=='__main__':main()
