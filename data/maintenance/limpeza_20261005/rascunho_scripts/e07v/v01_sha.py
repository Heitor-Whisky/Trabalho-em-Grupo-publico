import json, hashlib, os
from pathlib import Path
from collections import Counter
ROOT=Path.cwd()
E=ROOT/"data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
f=json.load(open(E/"fontes.json",encoding="utf-8"))
ok=bad=miss=0; tot=0
docs={}
for it in f:
    p=ROOT/it["arquivo"]
    if not p.exists():
        miss+=1; print("MISSING",it["arquivo"]); continue
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    if h==it["sha256"]: ok+=1
    else: bad+=1; print("BAD",it["arquivo"])
    if it["arquivo"].endswith(".zip"): tot+=p.stat().st_size
    docs.setdefault(it.get("document_id"),it)
print("ok",ok,"bad",bad,"miss",miss,"zip bytes",tot/1e6)
print("docs",len(docs))
for k,v in docs.items(): print(k,v.get("company_id"),v.get("data_disponibilidade"),v["descricao"][:110])
# files on disk not in fontes.json
reg={str((ROOT/it["arquivo"]).resolve()).lower() for it in f}
nr=[p for p in (E/"fontes").rglob("*") if p.is_file() and str(p.resolve()).lower() not in reg]
print("nao registrados",len(nr)); print(Counter(p.suffix for p in nr))
print([p.name for p in nr][:30])
