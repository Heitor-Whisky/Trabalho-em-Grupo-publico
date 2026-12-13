"""Extrai PDFs anexados em base64 dentro do XML (layout novo) ou do .itr/.dfp de um pacote do RAD. Não executa nada. Rodar com python -I.
Uso: python -I e4b_anexos.py fontes/<caso>/<doc>.zip"""
import base64
import io
import pathlib
import re
import subprocess
import sys
import zipfile

path = pathlib.Path(sys.argv[1])
z = zipfile.ZipFile(path)
blobs = []
for i in z.infolist():
    data = z.read(i)
    if i.filename.lower().endswith((".itr", ".dfp")):
        y = zipfile.ZipFile(io.BytesIO(data))
        for j in y.infolist():
            if j.filename.lower().endswith(".xml"):
                blobs.append(y.read(j))
    elif i.filename.lower().endswith(".xml"):
        blobs.append(data)
n = 0
for b in blobs:
    for m in re.finditer(rb"JVBERi0[A-Za-z0-9+/=\s]+", b):
        raw = base64.b64decode(re.sub(rb"\s", b"", m.group(0)) + b"===")
        target = path.with_name(f"{path.stem}_anexo{n}.pdf")
        target.write_bytes(raw)
        subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(target), str(target.with_suffix(".txt"))], check=False, stderr=subprocess.DEVNULL)
        print(target.name, len(raw))
        n += 1
print("anexos", n)
