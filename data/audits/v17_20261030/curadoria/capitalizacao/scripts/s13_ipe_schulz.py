"""Schulz documents of 2018-11/12 in the local IPE annual index (frozen by eventos_documentados_v15): delivery date and link."""
import csv
import glob
import io
import zipfile

for f in glob.glob("data/research/eventos_documentados_v15_20261024/ipe/*.zip"):
    z = zipfile.ZipFile(f)
    n = z.namelist()[0]
    if "2018" not in n:
        continue
    print(f, n)
    rows = csv.DictReader(io.StringIO(z.read(n).decode("latin1")), delimiter=";")
    for r in rows:
        if "SCHULZ" in r.get("Nome_Companhia", "").upper() and r.get("Data_Referencia", "")[:7] in ("2018-11", "2018-12") or (
                "SCHULZ" in r.get("Nome_Companhia", "").upper() and r.get("Data_Entrega", "")[:7] in ("2018-11", "2018-12")):
            print(r.get("Data_Referencia"), r.get("Data_Entrega"), r.get("Categoria"), r.get("Tipo"), r.get("Assunto", "")[:70], r.get("Link_Download"))
