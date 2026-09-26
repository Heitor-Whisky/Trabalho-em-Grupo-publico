"""Seal round8 outputs and verify frozen inputs without modifying them."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path('data/research/round8')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def main():
    baseline=json.loads((ROOT/'round7_baseline.json').read_text(encoding='utf8'))
    checks={}
    for group in ('input_sha256','raw_source_sha256','files_sha256'):
        failures=[]
        for name,expected in baseline[group].items():
            path=Path('data/research/round7')/name if group=='files_sha256' else Path(name)
            if not path.exists() or sha(path)!=expected:failures.append(str(path))
        checks[group]=dict(checked=len(baseline[group]),mismatches=failures)
    (ROOT/'preservation_check.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
    if any(r['mismatches'] for r in checks.values()):raise RuntimeError('Frozen input changed; manifest not sealed')
    status=subprocess.check_output(['git','status','--short'],text=True,encoding='utf8')
    (ROOT/'git_final.txt').write_text(status,encoding='utf8')
    code=['marketdata/services/cotahist_audit.py','marketdata/services/cvm_event_catalog.py',
          'marketdata/services/market_tools.py','marketdata/services/structured_events.py',
          'scripts/audit_round8_cotahist.py','scripts/probe_round8.py','scripts/round8_liquidity.py',
          'scripts/round8_event_evidence.py','scripts/seal_round8.py','tests/test_round8.py','docs/MARKET_PRODUCTS.md']
    payload=dict(run_id='round8',sealed_at=datetime.now(timezone.utc).isoformat(),
        git_head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),git_dirty=bool(status),
        scope=json.loads((ROOT/'scope_v1.json').read_text(encoding='utf8')),
        liquidity=json.loads((ROOT/'liquidity_summary.json').read_text(encoding='utf8')),
        candidates=json.loads((ROOT/'candidate_metrics_summary.json').read_text(encoding='utf8')),
        event_windows=json.loads((ROOT/'event_window_coverage.json').read_text(encoding='utf8')),
        preservation=checks,code_sha256={n:sha(n) for n in code},
        files_sha256={str(p.relative_to(ROOT)):sha(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name!='manifest.json'},
        limitations=['Annual 2025 completeness unresolved outside independently corroborated dates',
                     'No annual event window certified; no new adjusted annual series generated',
                     'Eight downloaded PDF contents not independently read in available runtime'])
    (ROOT/'manifest.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(dict(sealed_files=len(payload['files_sha256']),preserved=checks)))


if __name__=='__main__':main()
