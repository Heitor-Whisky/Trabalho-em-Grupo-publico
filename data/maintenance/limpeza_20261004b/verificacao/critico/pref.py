import json,sys
from pathlib import Path
H=Path(sys.argv[1])
pref=tuple(sys.argv[2].split(","))
for line in H.open(encoding="utf-8"):
    d=json.loads(line)
    if "f" not in d: continue
    if d["f"].startswith(pref):
        print(d["f"],d["l"],d["k"],d["t"][:230])
