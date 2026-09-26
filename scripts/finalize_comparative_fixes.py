"""Verify preserved inputs and package audit evidence without promoting a panel."""
import argparse,hashlib,json,subprocess,xml.etree.ElementTree as ET
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output
baseline=json.loads((out/'before.json').read_text(encoding='utf8'))
protected={k:h for k,h in baseline.items() if k.replace('\\','/').startswith(('data/','config')) or k.endswith('.xlsx')}
for k,h in protected.items():assert digest(REPO/k)==h,k
extra={}
for name,key in [('real_routes_manifest.json','inputs'),('GPA_public_routes.json','catalog_hashes'),
                 ('indicator_before_manifest.json','inputs'),('indicator_after_manifest.json','inputs')]:
    data=json.loads((out/name).read_text(encoding='utf8'));extra.update(data[key])
for snapshot in json.loads((out/'yahoo_local/validation.json').read_text(encoding='utf8'))['snapshots']:extra.update(snapshot['inputs'])
for k,h in extra.items():assert digest(k)==h,k
tests=[]
for f in sorted(out.glob('tests*.xml')):
    for suite in ET.parse(f).getroot().iter('testsuite'):
        tests.append({'file':f.name,**{k:int(suite.attrib.get(k,0)) for k in ['tests','failures','errors','skipped']}})
(out/'test_runs.json').write_text(json.dumps(tests,indent=2),encoding='utf8')
new_or_modified={}
for folder in ['marketdata','ui','tests','docs']:
    for f in (REPO/folder).rglob('*'):
        if f.is_file() and '__pycache__' not in f.parts:
            name=str(f.relative_to(REPO));sha=digest(f)
            if baseline.get(name)!=sha:new_or_modified[name]=sha
for f in [REPO/'README.md',*REPO.glob('scripts/*comparative*.py'),REPO/'scripts/measure_comparability_scope.py',
          REPO/'scripts/measure_indicator_context_impact.py',REPO/'scripts/verify_yahoo_local_diagnostics.py',REPO/'scripts/verify_gpa_public_routes.py']:
    if f.is_file():new_or_modified[str(f.relative_to(REPO))]=digest(f)
(out/'git_after.txt').write_text(subprocess.check_output(['git','status','--short'],cwd=REPO,text=True),encoding='utf8')
manifest={'task':'AUD-01 to AUD-04 comparative audit corrections','protected_baseline_files':len(protected),
    'additional_input_entries_checked':len(extra),'input_changes':0,'panel_promoted':False,'downloads':False,'commits':False,
    'protected_input_hashes':protected,'additional_input_hashes':extra,'code_and_documentation':new_or_modified,
    'tests':tests,'artifacts':{str(f.relative_to(out)):digest(f) for f in out.rglob('*') if f.is_file()
        and 'source_before' not in f.parts and f.name!='manifesto_correcao.json'}}
(out/'manifesto_correcao.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps({k:manifest[k] for k in ['protected_baseline_files','additional_input_entries_checked','input_changes','panel_promoted','downloads']}))
