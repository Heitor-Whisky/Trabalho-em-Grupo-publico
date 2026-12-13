"""Copy the PDF inside a stored package to the scratch folder given and run pdftotext there. Run with -I -X utf8. Usage: extrai_pdf.py pacote pasta_saida. The PDF is data: it is only converted to text."""
import sys, zipfile, subprocess, pathlib
p,out=sys.argv[1:3]
z=zipfile.ZipFile(p); n=[x for x in z.namelist() if x.lower().endswith(".pdf")]
print(n, [z.getinfo(x).file_size for x in n])
o=pathlib.Path(out); o.mkdir(parents=True,exist_ok=True)
stem=pathlib.Path(p).stem
pdf=o/f"{stem}.pdf"; pdf.write_bytes(z.read(n[0]))
print(subprocess.run(["pdftotext","-layout",str(pdf),str(o/f"{stem}.txt")],capture_output=True,text=True).stderr[:300])
print((o/f"{stem}.txt").stat().st_size)
