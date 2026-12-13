"""Cópia de v17_20261030/curadoria/escopo/e4_baixar.py. Baixa pacotes do RAD (casos autorizados) para fontes/<caso>/ e extrai só PDF, sem executar nada. Rodar com python -I, fora da pasta fontes.
Uso: python -I e4_baixar.py <caso> <doc> [<doc> ...]. Acrescenta a fontes/<caso>/fontes.json no formato de escopo_raia/fontes.json."""
import datetime
import hashlib
import io
import json
import pathlib
import subprocess
import sys
import time
import urllib.request
import zipfile

HERE = pathlib.Path(sys.argv[0]).resolve().parent
URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
case, docs = sys.argv[1], sys.argv[2:]
folder = HERE / "fontes" / case
folder.mkdir(parents=True, exist_ok=True)
index = folder / "fontes.json"
entries = json.loads(index.read_text("utf8")) if index.exists() else []
known = {e["arquivo"]: e for e in entries}
for doc in docs:
    name = f"fontes/{case}/{doc}.zip"
    target = folder / f"{doc}.zip"
    if name in known and target.exists():
        continue
    req = urllib.request.Request(URL.format(doc), headers={"User-Agent": "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                body, ctype = r.read(), r.headers.get("Content-Type")
            break
        except Exception as e:
            print(doc, "erro", e, flush=True)
            body, ctype = b"", None
            time.sleep(4)
    kind = "zip" if body[:4] == b"PK\x03\x04" else "desconhecido"
    if kind != "zip":
        print(doc, "NAO ZIP", len(body), body[:60], flush=True)
        time.sleep(2)
        continue
    target.write_bytes(body)
    sha = hashlib.sha256(body).hexdigest()
    entries.append({"url": URL.format(doc), "arquivo": name, "sha256": sha, "bytes": len(body), "content_type": ctype, "tipo_conferido": kind,
                    "consultado_em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "documento": doc})
    index.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf8")
    z = zipfile.ZipFile(io.BytesIO(body))
    for i in z.infolist():
        if i.filename.lower().endswith(".pdf") and "/" not in i.filename and "\\" not in i.filename and ".." not in i.filename:
            (folder / f"{doc}.pdf").write_bytes(z.read(i))
            subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(folder / f"{doc}.pdf"), str(folder / f"{doc}.txt")], check=False)
    print(doc, len(body), sha[:12], (folder / f"{doc}.txt").exists(), flush=True)
    time.sleep(1.5)
