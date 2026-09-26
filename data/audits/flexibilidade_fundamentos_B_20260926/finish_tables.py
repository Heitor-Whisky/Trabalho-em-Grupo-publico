from pathlib import Path
import subprocess,sys,time,json
O=Path(__file__).parent
while not (O/'regenerated_v4/regeneration_manifest.json').exists():time.sleep(10)
steps=['package.py','validate_data.py','coverage_recovery.py','continuity_compare.py','diagnostics_extended.py','restriction_details.py','independent_recovery.py']
state=[]
for step in steps:
    print('START',step,flush=True)
    with (O/(step.removesuffix('.py')+'.log')).open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-B','-X','utf8',str(O/step)],stdout=stream,stderr=subprocess.STDOUT)
    state.append(dict(step=step,exit_code=result.returncode))
    (O/'table_pipeline.json').write_text(json.dumps(state,indent=2),'utf8')
    print('END',step,result.returncode,flush=True)
    if result.returncode:sys.exit(result.returncode)
