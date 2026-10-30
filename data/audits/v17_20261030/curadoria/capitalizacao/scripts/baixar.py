"""Fetch one RAD package to fontes/<caso>/ and register it in fontes/fontes.json. Run with -I -X utf8 from the repo root.
Usage: baixar.py <caso> <sequencia> <tipo> <data_disponibilidade> <descricao>. Downloaded bytes are stored, never executed; a file already there is not fetched again."""
import sys, json, hashlib, time, datetime
from pathlib import Path
import httpx
D=Path("data/audits/v17_20261030/curadoria/capitalizacao/fontes")
URL="https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
UA="Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"
caso,seq,tipo,disp,desc=sys.argv[1:6]
folder=D/caso; folder.mkdir(parents=True,exist_ok=True)
path=folder/f"{seq}.zip"
reg_path=D/"fontes.json"
reg=json.loads(reg_path.read_text("utf8")) if reg_path.exists() else []
if path.exists():
    print("ja existe",path); sys.exit(0)
r=httpx.get(URL.format(seq),headers={"User-Agent":UA},timeout=180,follow_redirects=True)
r.raise_for_status()
c=r.content
kind="zip" if c[:4]==b"PK\x03\x04" else ("pdf" if c[:4]==b"%PDF" else "outro")
if kind!="zip":
    path=path.with_suffix("."+("pdf" if kind=="pdf" else "bin"))
path.write_bytes(c)
reg.append({"url":URL.format(seq),"arquivo":path.relative_to(D).as_posix(),"sha256":hashlib.sha256(c).hexdigest(),"bytes":len(c),"content_type":r.headers.get("content-type"),
            "tipo_conferido":kind,"consultado_em":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),"data_disponibilidade":disp,"tipo_documento":tipo,"descricao":desc})
reg_path.write_text(json.dumps(reg,ensure_ascii=False,indent=2),"utf8")
print(seq,kind,len(c))
time.sleep(1.2)
