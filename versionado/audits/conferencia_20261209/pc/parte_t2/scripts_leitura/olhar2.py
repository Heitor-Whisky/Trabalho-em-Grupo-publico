import sys, zipfile, io, re
z = zipfile.ZipFile(sys.argv[1]); inner = [n for n in z.namelist() if n.lower().endswith(('.itr','.dfp'))][0]
zi = zipfile.ZipFile(io.BytesIO(z.read(inner)))
a = zi.read('AnexoTexto.xml').decode('utf-8','replace'); print(re.findall(r'<(\w+)>', a)[:40]); print(a[:1500])
d = zi.read('AnexoDocumento.xml').decode('utf-8','replace'); print(re.findall(r'<(\w+)>', d)[:40]); print(d[:600])
