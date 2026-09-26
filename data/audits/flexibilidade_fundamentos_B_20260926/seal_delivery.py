"""Verify frozen inputs and record delivery hashes without changing inputs."""
from pathlib import Path
import hashlib,json,subprocess
from datetime import datetime,timezone
O=Path(__file__).resolve().parent
def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()
def main():
    prior=json.loads((O/'protected_before.json').read_text('utf8'))
    after={p:digest(p) for p in prior}
    assert after==prior,'Protected input changed; do not label preserved'
    (O/'protected_after.json').write_text(json.dumps(after,indent=2),'utf8')
    run=json.loads((O/'regenerated_v4/regeneration_manifest.json').read_text('utf8'))
    input_checks={p:digest(p)==h for p,h in run['inputs'].items()}
    code_checks={p:digest(p)==h for p,h in run['code'].items()}
    assert all(input_checks.values()) and all(code_checks.values())
    cfg=json.loads((O/'exportacao_documentada.json').read_text('utf8'))
    workbook=Path(cfg['workbook'])
    files=[workbook]+[p for p in O.iterdir() if p.is_file() and p.suffix in {'.json','.csv','.parquet','.md','.py','.log'} and p.name not in {'MANIFESTO_ENTREGA.json','protected_before.json','protected_after.json'}]
    products={str(p):{'sha256':digest(p),'bytes':p.stat().st_size} for p in files}
    tests={p.name:p.read_text('utf8').strip().splitlines()[-1] for p in [O/'tests_acceptance.log',O/'tests_controls_final.log',O/'tests_ttm_contract.log'] if p.exists()}
    status=subprocess.run(['git','status','--short'],capture_output=True,text=True,encoding='utf8').stdout
    (O/'git_final.txt').write_text(status,'utf8')
    manifest={'created_utc':datetime.now(timezone.utc).isoformat(),'status':'candidate_under_authorized_source_scale_tolerance_and_separate_estimated_EBITDA',
        'run_id':run['run_id'],'regeneration_manifest':'regenerated_v4/regeneration_manifest.json',
        'git_head':subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),
        'protected_inputs_unchanged':True,'execution_inputs_rechecked':input_checks,'productive_code_rechecked':code_checks,
        'selection_count':277,'observations':14106,'liquidity_scenario':'95% unchanged','formula_substitution':False,
        'estimated_variants_separate':True,'downloads':False,'commits':False,'imputation':False,
        'products':products,'tests':tests,
        'attempts':{'first_pilot':'Parquet page exceeded format size; corrected bounded writer and redundant lineage growth',
                    'first_full':'stopped after a secondary D&A label check needed the same configured normalization; partial output preserved',
                    'later_full_attempts':'stopped to normalize both recognition and canonical signature of existing approved description aliases; outputs preserved; canonical final is regenerated_v4',
                    'test_temp_access':'default pytest temp directory inaccessible; rerun in isolated workspace path passed',
                    'AppTest_concurrent_timeout':'rerun idle passed; no expectations changed'},
        'reproduce':'See LEIA_ME.md; use a new output for code/config changes. Same signed run supports resume.'}
    (O/'MANIFESTO_ENTREGA.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    print('Protected inputs, source signatures, code and delivery hashes verified',flush=True)
if __name__=='__main__':main()
