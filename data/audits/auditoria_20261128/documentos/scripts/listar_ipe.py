"""Selects, in the IPE annual indexes of the CVM open data (stored by baixar.py in fontes/IPE_INDICE/), the documents on the share issues of
MBRF3 (September 2025) and AXIA3 (November 2025 to January 2026), and writes fontes/alvos_ipe.json for baixar.py.
Run with -I -X utf8. The protocols were chosen by reading the subjects; a protocol missing from the index stops the script."""
import csv
import io
import json
import zipfile
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "fontes"
CASES = {"2437": ("AXIA3", {"1450656", "1450654", "1450665", "1454311", "1454315", "1454335", "1454317", "1459593", "1459605", "1459635", "1459826", "1460667",
                            "1464486", "1465682"}),
         "20788": ("MBRF3", {"1420565", "1421385", "1421389", "1421390", "1425399", "1425514", "1426142", "1426144", "1431930"})}

out, found = [], set()
for path in sorted((D / "IPE_INDICE").glob("*.zip")):
    z = zipfile.ZipFile(path)
    for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("latin1")), delimiter=";"):
        cd = (r.get("Codigo_CVM") or "").lstrip("0")
        if cd not in CASES:
            continue
        case, wanted = CASES[cd]
        protocol = next((p.split("=")[1] for p in r["Link_Download"].split("&") if p.startswith("numProtocolo=")), "")
        if protocol not in wanted:
            continue
        found.add(protocol)
        out.append({"caso": case, "company_id": f"BR_CVM_{cd.zfill(6)}", "nome": f"ipe_{protocol}", "url": r["Link_Download"], "tipo_documento": "IPE",
                    "sequencia": protocol, "versao": r["Versao"], "referencia": r["Data_Referencia"], "entrega": r["Data_Entrega"],
                    "descricao": " | ".join(x for x in (r["Categoria"], r["Tipo"], r["Especie"], r["Assunto"]) if x), "origem": f"IPE, {path.name}"})
missing = set().union(*(w for _, w in CASES.values())) - found
if missing:
    raise SystemExit(f"protocolos fora do índice: {missing}")
(D / "alvos_ipe.json").write_text(json.dumps(sorted(out, key=lambda x: (x["caso"], x["entrega"])), ensure_ascii=False, indent=1), "utf8")
for x in out:
    print(x["caso"], x["entrega"], x["sequencia"], x["descricao"][:120], x["url"][:60])
print(len(out))
