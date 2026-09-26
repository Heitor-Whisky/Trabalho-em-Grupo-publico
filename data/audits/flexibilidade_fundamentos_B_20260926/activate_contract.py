from pathlib import Path
import json
O=Path(__file__).resolve().parent
run=json.loads((O.parent/'recuperacao_cobertura_B_20260926/run_complete_reproduce_v2.json').read_text('utf8'))
contract=json.loads(Path(run['integration']['dependency_contract']).read_text('utf8'))
contract['version']+='-estimated-v1'
for period in ['quarter','ttm']:
    rule={'variable':'ebitda_estimated_'+period,'components':['ebit_'+period,'dda_estimated_'+period]}
    if not any(r['variable']==rule['variable'] for r in contract['identities']):contract['identities'].append(rule)
dest=O/'dependency_contract.json';dest.write_text(json.dumps(contract,indent=2),encoding='utf8')
for name in ['run.json','pilot_run.json']:
    path=O/name;config=json.loads(path.read_text('utf8'))
    config['integration']['dependency_contract']=str(dest)
    path.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf8')
print('Estimated EBITDA identities added; original formulas preserved.')
