from pathlib import Path
import time,subprocess,sys,json
O=Path(__file__).parent
while not (O/'pilot_run.json').exists():time.sleep(10)
for script,args in [('activate_contract.py',[]),('marketdata',['regenerate-derived',str(O/'pilot_run.json')]),('validate_pilot.py',[])]:
    command=[sys.executable,'-B','-X','utf8']+(['-m',script]+args if script=='marketdata' else [str(O/script)]+args)
    logfile='pilot.log' if script=='marketdata' else script+'.log'
    print('START',script,flush=True)
    with (O/logfile).open('w',encoding='utf8') as f:r=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT)
    print('END',script,r.returncode,flush=True)
    if r.returncode:sys.exit(r.returncode)
