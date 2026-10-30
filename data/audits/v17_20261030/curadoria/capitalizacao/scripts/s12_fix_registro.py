"""One-off fix of the registry: the two first Schulz test downloads got estimated dates; these are the delivery dates of the capitalization."""
import json
from pathlib import Path
p=Path("data/audits/v17_20261030/curadoria/capitalizacao/fontes/fontes.json")
r=json.loads(p.read_text("utf8"))
fix={"schulz/109589.zip":("2021-11-09","ITR 2021-09-30 Schulz"),"schulz/113893.zip":("2022-04-22","FRE Schulz v5 2022: classe 21, Preferencial Classe U")}
for x in r:
    if x["arquivo"] in fix: x["data_disponibilidade"],x["descricao"]=fix[x["arquivo"]]
p.write_text(json.dumps(r,ensure_ascii=False,indent=2),"utf8")
print(len(r),sum(x["bytes"] for x in r)/1e6,all(x["tipo_conferido"]=="zip" for x in r))
