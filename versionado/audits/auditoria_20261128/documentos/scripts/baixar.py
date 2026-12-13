"""Downloads the documents of fontes/alvos.json (RAD) and of fontes/alvos_ipe.json (IPE, from listar_ipe.py) to fontes/<caso>/ and registers them in fontes/fontes.json.
Adapted from data/audits/v17_20261030/curadoria/capitalizacao/scripts/baixar.py. Run with -I -X utf8 from any folder.
Usage: baixar.py [sequencia ...] (no argument: everything). At least 1.5 s between requests. The bytes are stored and never executed; the
extension comes from the first bytes; a file already registered with the same sha256 is not fetched again."""
import datetime
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "fontes"
REG = D / "fontes.json"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
UA = "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"
last = 0.0


def fetch(client, url):
    global last
    error = None
    for attempt in range(3):
        wait = 1.5 - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
        try:
            r = client.get(url)
            last = time.monotonic()
            r.raise_for_status()
            return r
        except httpx.HTTPError as exc:
            last, error = time.monotonic(), exc
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url}: {error}")


def kind_of(content):
    for magic, kind in ((b"PK\x03\x04", "zip"), (b"%PDF", "pdf")):
        if content.startswith(magic):
            return kind
    return "bin"


def main():
    items = [dict(t, url=RAD.format(t["sequencia"]), nome=t["sequencia"], origem="RAD") for t in json.loads((D / "alvos.json").read_text("utf8"))]
    for year in ("2025", "2026"):
        name = f"ipe_cia_aberta_{year}"
        items.append({"caso": "IPE_INDICE", "company_id": "", "nome": name, "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/{name}.zip",
                      "tipo_documento": "indice IPE", "sequencia": "", "versao": "", "referencia": year, "entrega": "", "origem": "dados abertos da CVM"})
    if (D / "alvos_ipe.json").exists():
        items += json.loads((D / "alvos_ipe.json").read_text("utf8"))
    chosen = set(sys.argv[1:])
    if chosen:
        items = [i for i in items if i["nome"] in chosen]
    reg = json.loads(REG.read_text("utf8")) if REG.exists() else []
    done = {r["url"]: r for r in reg}
    failed = []
    with httpx.Client(headers={"User-Agent": UA}, timeout=180, follow_redirects=True) as client:
        for i in items:
            old = done.get(i["url"])
            if old and (D / old["arquivo"]).exists() and hashlib.sha256((D / old["arquivo"]).read_bytes()).hexdigest() == old["sha256"]:
                continue
            try:
                r = fetch(client, i["url"])
            except RuntimeError as exc:
                failed.append(i["nome"])
                print("FALHOU", i["caso"], i["nome"], exc)
                continue
            content = r.content
            kind = kind_of(content)
            path = D / i["caso"] / f"{i['nome']}.{kind}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            row = {"caso": i["caso"], "company_id": i["company_id"], "url": i["url"], "url_final": str(r.url) if str(r.url) != i["url"] else "", "arquivo": path.relative_to(D).as_posix(),
                   "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content), "content_type": r.headers.get("content-type"),
                   "tipo_conferido": kind, "tipo_documento": i["tipo_documento"], "sequencia": i["sequencia"], "versao": i["versao"],
                   "referencia": i["referencia"], "entrega": i["entrega"], "ativo": i.get("ativo", ""), "apresentacao": i.get("apresentacao", ""),
                   "descricao": i.get("descricao", ""), "origem_listagem": i["origem"] + (f", categoria {i['categoria_rad']}" if i.get("categoria_rad") else ""),
                   "consultado_em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            reg = [x for x in reg if x["url"] != i["url"]] + [row]
            reg.sort(key=lambda x: (x["caso"], x["tipo_documento"], x["entrega"], str(x["sequencia"])))
            REG.write_text(json.dumps(reg, ensure_ascii=False, indent=2), "utf8")
            print(i["caso"], i["tipo_documento"], i["nome"], kind, len(content), flush=True)
    print(len(reg), "registrados;", "falharam:", failed or "nenhum")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
