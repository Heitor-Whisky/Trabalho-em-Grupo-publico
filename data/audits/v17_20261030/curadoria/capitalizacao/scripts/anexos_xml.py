"""Extract the attachments embedded (base64) in a new-layout ITR/DFP XML of a stored package to a scratch folder and convert PDFs to text.
Run with -I -X utf8. Usage: anexos_xml.py pacote pasta_saida. Attachments are data: only pdftotext reads them."""
import sys, re, zipfile, base64, pathlib, subprocess
p,out=sys.argv[1:3]; o=pathlib.Path(out); o.mkdir(parents=True,exist_ok=True); stem=pathlib.Path(p).stem
z=zipfile.ZipFile(p); n=[x for x in z.namelist() if re.search(r"(ITR|DFP)\d\d-\d\d-\d{4}v\d+\.xml$",x)][0]
b=z.read(n)
tags=sorted({m.group(1).decode() for m in re.finditer(rb"<([A-Za-z]+)>[A-Za-z0-9+/=\s]{2000,}</",b)})
print(tags)
k=0
for m in re.finditer(rb"<([A-Za-z]+)>([A-Za-z0-9+/=\s]{2000,})</",b):
    raw=base64.b64decode(re.sub(rb"\s",b"",m.group(2))+b"===")
    kind="pdf" if raw[:4]==b"%PDF" else "bin"
    k+=1; f=o/f"{stem}_{k}_{m.group(1).decode()}.{kind}"; f.write_bytes(raw)
    print(f.name,len(raw),kind)
    if kind=="pdf": print(subprocess.run(["pdftotext","-layout",str(f),str(f.with_suffix(".txt"))],capture_output=True,text=True).stderr[:200])
