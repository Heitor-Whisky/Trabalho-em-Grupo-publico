"""Checks the delivery: targets = files on disk = fontes.json = composicao_documentos.csv, sha256, ZIP CRC, and a cause for every empty
quantity. Run with -I -X utf8."""
import collections
import csv
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "fontes"
load = lambda n: json.loads((D / n).read_text("utf8"))  # noqa: E731
reg, rows = load("fontes.json"), list(csv.DictReader((ROOT / "composicao_documentos.csv").open(encoding="utf8", newline="")))
docs = [r for r in reg if r["caso"] != "IPE_INDICE"]
key = lambda r: (r["caso"], r["tipo_documento"], str(r["sequencia"]))  # noqa: E731
targets = load("alvos.json") + load("alvos_ipe.json")
assert sorted(map(key, targets)) == sorted(map(key, docs)) == sorted(map(key, rows)) and len(set(map(key, rows))) == len(rows)
disk = sorted(p.relative_to(D).as_posix() for p in D.glob("*/*"))
assert disk == sorted(r["arquivo"] for r in reg), "arquivos em disco e no registro diferem"
bad_crc = []
for r in reg:
    path = D / r["arquivo"]
    content = path.read_bytes()
    assert (hashlib.sha256(content).hexdigest(), len(content)) == (r["sha256"], r["bytes"]), path
    if r["tipo_conferido"] == "zip" and (name := zipfile.ZipFile(path).testzip()):
        bad_crc.append((r["arquivo"], name))
    if r["caso"] != "IPE_INDICE":
        assert r["tipo_conferido"] == ("pdf" if r["tipo_documento"] == "IPE" else "zip"), path
for r in rows:
    assert r["observacao"] and "SEM LEITURA" not in r["observacao"] and "não lido" not in r["observacao"], r["arquivo"]
    if r["tipo_documento"] in ("ITR", "DFP"):
        assert r["escala"] and all(r[c] for c in ("q_ON_integralizado", "q_PN_integralizado", "q_ON_tesouraria", "q_PN_tesouraria")) or "ausentes" in r["observacao"], r["arquivo"]
print("por caso:", dict(collections.Counter(r["caso"] for r in reg)), "total", len(reg), "bytes", sum(r["bytes"] for r in reg))
print("CRC com erro:", bad_crc or "nenhum")
print("OK:", len(rows), "linhas")
