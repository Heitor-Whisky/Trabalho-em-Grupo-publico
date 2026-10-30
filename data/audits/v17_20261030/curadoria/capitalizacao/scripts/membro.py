"""Print a member of a stored package (optionally of the inner .fre/.itr/.dfp zip) as text. Run with -I -X utf8. Usage: membro.py pacote nome [limite]. Only reads."""
import sys, io, zipfile, re
p,name=sys.argv[1:3]; lim=int(sys.argv[3]) if len(sys.argv)>3 else 6000
z=zipfile.ZipFile(p)
def find(z):
    for n in z.namelist():
        if n==name or (name.startswith("*") and n.endswith(name[1:])): return z.read(n)
    for n in z.namelist():
        if n.lower().endswith((".itr",".dfp",".fre")):
            y=zipfile.ZipFile(io.BytesIO(z.read(n)))
            for m in y.namelist():
                if m==name or (name.startswith("*") and m.endswith(name[1:])): return y.read(m)
b=find(z)
for enc in ("utf-8-sig","utf-16","latin1"):
    try: t=b.decode(enc); break
    except Exception: pass
t=re.sub(r">\s*<",">\n<",t)
print(t[:lim])
