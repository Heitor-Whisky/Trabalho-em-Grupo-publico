"""Baixa os avisos 1090853 e 1315084 da 016705 (autorizado pelo Heitor no cartão "Baixar os 2 avisos", 22/12/2026 17:28:30 UTC); antes, as 3 versões da ata (cartão "Baixar as 3 versões", 17:18:08 UTC). Dados não confiáveis: grava bytes, não abre nem executa.
Uma conexão, pausa de 2 s, até 3 tentativas com espera; para em 429/403 ou se o C: ficar com menos de 5 GB. Retomável pelo indice.csv."""
import csv, hashlib, shutil, sys, time
from pathlib import Path
import httpx
LISTA=Path(sys.argv[1]); DEST=Path(sys.argv[2]); DEST.mkdir(parents=True,exist_ok=True)
IDX=DEST/"indice.csv"; CAMPOS=["protocolo","company_id","entrega","lista","url","arquivo","bytes","sha256","status","http","erro","tentativas","baixado_em"]
feitos={}
if IDX.exists():
    for r in csv.DictReader(open(IDX,encoding="utf-8",newline="")): feitos[r["protocolo"]]=r
novo=not IDX.exists(); fo=open(IDX,"a",encoding="utf-8",newline=""); w=csv.DictWriter(fo,fieldnames=CAMPOS)
if novo: w.writeheader()
def ext(b):
    if b[:4]==b"%PDF": return "pdf"
    if b[:4]==b"PK\x03\x04": return "zip"
    if b[:8]==b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": return "ole"
    if b[:5].lower() in (b"<!doc",b"<html"): return "html"
    return "bin"
lista=list(csv.DictReader(open(LISTA,encoding="utf-8",newline="")))
cli=httpx.Client(timeout=90,follow_redirects=True,headers={"User-Agent":"Mozilla/5.0 (pesquisa academica; download lento)"})
ok=falha=0
for r in lista:
    p=r["protocolo"]
    if feitos.get(p,{}).get("status")=="ok": continue
    if shutil.disk_usage(DEST).free/1e9<5: print("PARADA: menos de 5 GB livres",flush=True); break
    reg={k:r.get(k,"") for k in ("protocolo","company_id","entrega","lista","url")}; erro=""; http=""
    for t in range(1,4):
        try:
            resp=cli.get(r["url"]); http=str(resp.status_code)
            if resp.status_code in (403,429): print("PARADA: servidor respondeu",http,flush=True); fo.close(); sys.exit(2)
            b=resp.content
            if resp.status_code==200 and len(b)>0:
                e=ext(b); f=DEST/f"{p}.{e}"; f.write_bytes(b)
                reg.update(arquivo=f.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),status="ok" if e!="html" else "html_em_vez_de_documento",http=http,erro="",tentativas=t)
                break
            erro=f"vazio ou http {http}"
        except Exception as ex: erro=type(ex).__name__+": "+str(ex)[:120]
        time.sleep(5*t)
    else:
        reg.update(arquivo="",bytes="",sha256="",status="falhou",http=http,erro=erro,tentativas=3)
    reg["baixado_em"]=time.strftime("%Y-%m-%dT%H:%M:%S"); w.writerow(reg); fo.flush()
    if reg["status"]=="ok": ok+=1
    else: falha+=1
    if (ok+falha)%25==0: print(time.strftime("%H:%M"),"ok",ok,"não ok",falha,flush=True)
    time.sleep(2)
print("FIM ok",ok,"não ok",falha,flush=True)
