from pathlib import Path
import json,os,subprocess,sys
O=Path(__file__).resolve().parent;P=O.parent/'recuperacao_cobertura_B_20260926'
old=json.loads((P/'test_command.json').read_text('utf8'))
tests=sorted({p for p in old if p.startswith('tests') and p.endswith('.py')}|
    {'tests/test_flexible_fundamentals.py','tests/test_account_labels.py'})
base=Path('.test_runs/flexible_acceptance');n=1
while base.with_name(base.name+str(n)).exists():n+=1
command=[sys.executable,'-B','-X','utf8','-m','pytest',*tests,'--basetemp='+str(base.with_name(base.name+str(n))),'-q','-p','no:cacheprovider']
(O/'test_command.json').write_text(json.dumps(command,indent=2),encoding='utf8')
with (O/'tests_acceptance.log').open('w',encoding='utf8') as f:
    p=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONPATH='.;tests',POLARS_MAX_THREADS='2'))
raise SystemExit(p.returncode)
