"""Repeat the recorded 347-test acceptance selection in a fresh local temp dir."""
from pathlib import Path
import os,re,subprocess,sys,uuid
O=Path(__file__).parent
files=re.findall(r'^(tests[\\/][^\s]+\.py)',(O/'tests_acceptance.log').read_text('utf8'),re.M)
assert len(files)==25 and len(set(files))==25
env=os.environ|{'PYTHONPATH':'.;tests','POLARS_MAX_THREADS':'2','PYTHONDONTWRITEBYTECODE':'1'}
temporary=Path('.test_runs')/('flexibility_recheck_'+uuid.uuid4().hex)
command=[sys.executable,'-B','-X','utf8','-m','pytest','-p','no:cacheprovider','--basetemp',str(temporary),*files]
print(' '.join(command),flush=True)
raise SystemExit(subprocess.call(command,env=env))
