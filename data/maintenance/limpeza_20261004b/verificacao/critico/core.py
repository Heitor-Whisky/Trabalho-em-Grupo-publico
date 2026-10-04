import json,sys
from pathlib import Path
H=Path(sys.argv[1])
pref=("ui/","marketdata/","config/","examples/","abrir_interface","config.yaml","pyproject","README.md","COMECE_AQUI","ENTREGA_FINAL/",".vscode/","docs/operacao/")
for line in H.open(encoding="utf-8"):
    d=json.loads(line)
    if "f" not in d: continue
    if d["f"].startswith(pref):
        ks=[k for k in d["k"] if k not in ("export_dir",)]
        if ks: print(d["f"],d["l"],ks,d["t"][:200])
