"""E21 (Smiles S.A., CVM 023140): baixa uma fonte pública para fontes/ e registra em fontes.json (url, arquivo, sha256, bytes, content_type,
consultado_em UTC, data_disponibilidade, descrição). Mesmo esquema do fontes.json da E09 e da E19 (cópia do baixar.py da E19).

Executar da raiz do projeto:
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/baixar.py <url> <arquivo> "<descrição>" [data_disponibilidade]
Limites: 50 MB por arquivo, 300 MB no tema. Um arquivo já registrado com o mesmo nome não é baixado de novo.
O ENET (RAD/CVM) devolve content-type text/html também para PDF: o tipo real é conferido pelos bytes iniciais e registrado em
"tipo_conferido" (pdf, zip, html, doc...); a extensão do arquivo segue o tipo conferido (.doc para OLE).
"""
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

O = Path(__file__).resolve().parent
F = O / "fontes"
REG = O / "fontes.json"
MAX_FILE, MAX_THEME = 50 * 2**20, 300 * 2**20
HEADERS = {"User-Agent": "Mozilla/5.0 (pesquisa academica; leitura de fonte publica)"}
EXT = {"pdf": ".pdf", "zip": ".zip", "ole (doc/xls)": ".doc", "rtf": ".rtf"}
MAGIC = [(b"%PDF", "pdf"), (b"PK\x03\x04", "zip"), (b"\xd0\xcf\x11\xe0", "ole (doc/xls)"), (b"{\\rtf", "rtf")]


def kind(data):
    for m, k in MAGIC:
        if data.startswith(m):
            return k
    head = data[:512].lower()
    return "html" if b"<html" in head or b"<!doctype" in head else "desconhecido"


def load():
    return json.loads(REG.read_text("utf8")) if REG.exists() else []


def main(url, name, description, available=None):
    F.mkdir(exist_ok=True)
    reg = load()
    if any(r["arquivo"] == f"fontes/{name}" for r in reg):
        print("já registrado:", name)
        return
    used = sum(p.stat().st_size for p in F.iterdir() if p.is_file())
    for attempt in range(5):  # o ENET às vezes devolve uma página vazia (HTML de ~4 kB) em vez do documento: tenta de novo
        r = requests.get(url, headers=HEADERS, timeout=180, stream=True)
        r.raise_for_status()
        data = b""
        for chunk in r.iter_content(1 << 16):
            data += chunk
            if len(data) > MAX_FILE:
                raise SystemExit("arquivo acima de 50 MB")
        if not (kind(data) == "html" and "rad.cvm.gov.br" in url):
            break
        time.sleep(3 * (attempt + 1))
    else:
        raise SystemExit(f"ENET devolveu só HTML: {url}")
    if used + len(data) > MAX_THEME:
        raise SystemExit("limite de 300 MB do tema")
    ext = EXT.get(kind(data))
    if ext and Path(name).suffix.lower() != ext:
        name = Path(name).stem + ext
    (F / name).write_bytes(data)
    reg.append({"url": url, "arquivo": f"fontes/{name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                "content_type": r.headers.get("content-type"), "tipo_conferido": kind(data),
                "consultado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "data_disponibilidade": available, "descricao": description})
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf8")
    print(name, len(data), reg[-1]["tipo_conferido"], reg[-1]["sha256"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
