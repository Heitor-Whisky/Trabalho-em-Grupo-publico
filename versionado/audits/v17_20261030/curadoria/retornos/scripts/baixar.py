"""Baixa os documentos de docs_selecionados.json para ../fontes/<caso>/ e registra em ../fontes/fontes.json. Rodar com python -I -X utf8.
Os bytes baixados sao gravados e nunca executados; arquivo ja existente nao e baixado de novo. Uso: baixar.py [caso ...]"""
import sys, json, hashlib, time, datetime, re
from pathlib import Path
import httpx
HERE = Path(__file__).resolve().parents[1]
D = HERE / "fontes"
UA = "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"
items = json.loads((HERE / "docs_selecionados.json").read_text("utf8"))
want = set(sys.argv[1:])
reg_path = D / "fontes.json"
reg = json.loads(reg_path.read_text("utf8")) if reg_path.exists() else []
have = {e["url"] + "|" + e["arquivo"].split("/")[0] for e in reg}
D.mkdir(exist_ok=True)
for it in items:
    if want and it["caso"] not in want:
        continue
    url = it["link"]
    if url + "|" + it["caso"] in have:
        continue
    m = re.search(r"numSequencia=(\d+)", url); p = re.search(r"numProtocolo=(\d+)", url)
    seq = m.group(1) if m and m.group(1) != "0" else "p" + (p.group(1) if p else hashlib.sha1(url.encode()).hexdigest()[:8])
    folder = D / it["caso"]; folder.mkdir(exist_ok=True)
    try:
        r = httpx.get(url, headers={"User-Agent": UA}, timeout=120, follow_redirects=True)
        r.raise_for_status()
    except Exception as e:
        print("FALHOU", it["caso"], url, repr(e)[:100]); continue
    c = r.content
    kind = "zip" if c[:4] == b"PK\x03\x04" else "pdf" if c[:4] == b"%PDF" else "html" if c[:200].lower().find(b"<html") >= 0 else "bin"
    path = folder / f"{seq}.{kind}"
    path.write_bytes(c)
    reg.append({"url": url, "arquivo": path.relative_to(D).as_posix(), "sha256": hashlib.sha256(c).hexdigest(), "bytes": len(c), "content_type": r.headers.get("content-type"),
                "tipo_conferido": kind, "consultado_em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data_disponibilidade": it["entrega"], "descricao": it["titulo"]})
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2), "utf8")
    print(it["caso"], seq, kind, len(c))
    time.sleep(0.8)
