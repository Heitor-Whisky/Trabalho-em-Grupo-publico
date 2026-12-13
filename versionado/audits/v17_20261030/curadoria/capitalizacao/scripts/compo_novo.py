"""ComposicaoCapital block of new-layout ITR/DFP XML (2022+) in a stored package; run with -I -X utf8. Only reads. Usage: compo_novo.py pacote..."""
import sys, re, zipfile
for p in sys.argv[1:]:
    z=zipfile.ZipFile(p)
    n=[x for x in z.namelist() if re.search(r"(ITR|DFP)\d\d-\d\d-\d{4}v\d+\.xml$",x)][0]
    t=z.read(n).decode("utf-8","ignore")
    i=t.find("<ComposicaoCapital")
    j=t.find("</ComposicaoCapital>",i)
    blk=re.sub(r"\s+"," ",t[i:j+20])
    print("==",p.split("/")[-1],n); print(blk[:700])
