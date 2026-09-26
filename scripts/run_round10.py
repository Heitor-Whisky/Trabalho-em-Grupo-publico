"""Frozen selection plus three isolated, one-change-at-a-time experiments."""
from pathlib import Path
import subprocess,sys,json,time
root=Path('data/research/round10');runs=[]
for scenario in ['full','semantic_only','dda_only','debt_only']:
    config=root/('research_config_v1.json' if scenario=='full' else f'config_{scenario}.json')
    start=time.time();print('Starting',scenario,flush=True)
    with (root/f'execution_{scenario}.log').open('w',encoding='utf8') as out:
        run=subprocess.run([sys.executable,'-B','-m','marketdata.services.research_conventions',str(config)],stdout=out,stderr=subprocess.STDOUT)
    runs.append(dict(scenario=scenario,exit_code=run.returncode,seconds=time.time()-start))
    (root/'execution_summary.json').write_text(json.dumps(runs,indent=2),encoding='utf8')
    if run.returncode:raise SystemExit(run.returncode)
    print('Finished',scenario,flush=True)
