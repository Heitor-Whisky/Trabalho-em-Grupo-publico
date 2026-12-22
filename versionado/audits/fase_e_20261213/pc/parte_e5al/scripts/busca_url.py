import sys, zipfile, io, csv
alvo={"1587840","1584151","1584227","1350804","1350801","1327393","1341762","1341844","1354156","1290633","1222602"}
achado={}
for z in sys.argv[1:]:
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            t=io.TextIOWrapper(zf.open(n),encoding="latin-1")
            for r in csv.DictReader(t,delimiter=";"):
                import re; m=re.search(r"numProtocolo=(\d+)",r.get("Link_Download","")); p=m.group(1) if m else None
                if p in alvo: achado.setdefault(p,set()).add((r["Codigo_CVM"],r["Nome_Companhia"][:25],r["Data_Entrega"],r["Categoria"][:30],r["Tipo"][:30],r["Assunto"][:60],r["Versao"],r["Link_Download"],z[-8:]))
for p in sorted(alvo):
    for x in sorted(achado.get(p,[("NAO ACHADO",)])): print(p,*x,sep=" | ")
