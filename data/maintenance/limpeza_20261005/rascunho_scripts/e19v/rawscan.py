import zipfile, io, csv, sys
ROOTS={2010:"data/raw/b3/cotahist"}
for y in range(2011,2021): ROOTS[y]="data/research/round3/raw"
PFX=("CAMB3","CAMB4","LEVE3","LEVE4","SUZB3","SUZB5","STBP3","STBP4","STBP11","PCAR4","PCAR5","CLSC4","CLSC6","TIET","GETI")
out=open(r"C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/e19v/rawscan.csv","w",newline="",encoding="utf8")
w=csv.writer(out); w.writerow(["ano","linha","data","bdi","codneg","tpmerc","nomres","especi","preult","totneg","quatot","voltot"])
for y,root in ROOTS.items():
    z=zipfile.ZipFile(f"{root}/COTAHIST_A{y}.ZIP")
    (n,)=[x for x in z.namelist() if x.lower().endswith(".txt")]
    with io.TextIOWrapper(z.open(n),encoding="latin1") as f:
        for i,l in enumerate(f,1):
            if l[:2]!="01": continue
            cod=l[12:24].strip()
            if cod.startswith(PFX):
                w.writerow([y,i,l[2:10],l[10:12],cod,l[24:27],l[27:39].strip(),l[39:49].strip(),int(l[108:121])/100,int(l[147:152]),int(l[152:170]),int(l[170:188])/100])
    print(y,flush=True)
out.close()
