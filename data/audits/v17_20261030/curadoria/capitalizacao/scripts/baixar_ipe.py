"""Fetch one IPE document to fontes/<caso>/ and register it. Run with -I -X utf8 from the repo root. Usage: baixar_ipe.py caso nome url data_disponibilidade descricao. Stored, never executed."""
import sys, json, hashlib, datetime
from pathlib import Path
import httpx
D=Path("data/audits/v17_20261030/curadoria/capitalizacao/fontes")
caso,nome,url,disp,desc=sys.argv[1:6]
r=httpx.get(url,headers={"User-Agent":"Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"},timeout=120,follow_redirects=True); r.raise_for_status()
c=r.content; kind="pdf" if c[:4]==b"%PDF" else ("zip" if c[:4]==b"PK\x03\x04" else "outro")
p=D/caso/f"{nome}.{ 'bin' if kind=='outro' else kind}"; p.write_bytes(c)
reg=json.loads((D/"fontes.json").read_text("utf8"))
reg.append({"url":url,"arquivo":p.relative_to(D).as_posix(),"sha256":hashlib.sha256(c).hexdigest(),"bytes":len(c),"content_type":r.headers.get("content-type"),"tipo_conferido":kind,"consultado_em":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),"data_disponibilidade":disp,"tipo_documento":"IPE","descricao":desc})
(D/"fontes.json").write_text(json.dumps(reg,ensure_ascii=False,indent=2),"utf8")
print(p,kind,len(c))
