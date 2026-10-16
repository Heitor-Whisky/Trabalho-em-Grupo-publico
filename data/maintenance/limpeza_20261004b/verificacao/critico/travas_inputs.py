import json
from pathlib import Path
R=Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
T=R/"data/audits/didatico_v9_20261003/travas"
bad=("completo2/reintegrado/analytical_long","completo2\\reintegrado\\analytical_long","reintegrado/partitions","reintegrado\\partitions","integration_partitions","cotahist/anos","cotahist\\anos","\\anos\\","/anos/",".test_runs","_export","saida_","scratchpad","Temp\\claude")
def walk(o,acc):
    if isinstance(o,dict):
        for v in o.values(): walk(v,acc)
    elif isinstance(o,list):
        for v in o: walk(v,acc)
    elif isinstance(o,str) and (":\\" in o or "/" in o or "\\" in o) and len(o)<400:
        acc.append(o)
n=0
for f in sorted(T.glob("*.json")):
    if f.name=="resultado.json": continue
    acc=[]; walk(json.loads(f.read_text("utf8")),acc)
    for p in acc:
        if any(b in p for b in bad): print("FLAG",f.name,p)
        q=Path(p)
        if q.is_absolute():
            n+=1
            if not q.exists(): print("MISSING",f.name,p)
print("absolute paths checked",n)
