# -*- coding: utf-8 -*-
"""E10: baixa uma fonte pública para fontes/ e registra em fontes.json.

Campos do registro: url, arquivo, sha256, bytes, consultado_em (UTC), data_disponibilidade, descricao.
Não baixa de novo se o arquivo já existe (só recalcula o sha256 e mantém a data da primeira consulta).
Limites: 50 MB por arquivo; o total da pasta é conferido contra 300 MB.

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/baixar.py URL NOME "descrição" [data_disponibilidade]
"""
import datetime as dt
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
REG = PASTA / "fontes.json"
LIMITE = 50 * 1024 * 1024
LIMITE_TEMA = 300 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11 E10)"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def registrar(url, arquivo, descricao, disponibilidade=None):
    reg = []
    for k in range(20):
        try:
            reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else []
            break
        except OSError:
            time.sleep(1.5)
    p = FONTES / arquivo
    antigo = next((r for r in reg if r["arquivo"] == f"fontes/{arquivo}"), None)
    item = {"url": url, "arquivo": f"fontes/{arquivo}", "sha256": sha256(p), "bytes": p.stat().st_size,
            "consultado_em": antigo["consultado_em"] if antigo else dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_disponibilidade": disponibilidade if disponibilidade is not None else (antigo or {}).get("data_disponibilidade"),
            "descricao": descricao}
    reg = [r for r in reg if r["arquivo"] != item["arquivo"]] + [item]
    for k in range(20):  # o OneDrive às vezes trava o arquivo por instantes (Errno 22)
        try:
            REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
            break
        except OSError:
            time.sleep(1.5)
    else:
        raise RuntimeError("fontes.json travado")
    return item


def baixar(url, arquivo, descricao, disponibilidade=None):
    FONTES.mkdir(parents=True, exist_ok=True)
    p = FONTES / arquivo
    if not p.exists():
        total = sum(f.stat().st_size for f in FONTES.glob("*") if f.is_file())
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r:
            corpo = r.read(LIMITE + 1)
        if len(corpo) > LIMITE:
            raise RuntimeError(f"arquivo acima de 50 MB: {url}")
        if total + len(corpo) > LIMITE_TEMA:
            raise RuntimeError("limite de 300 MB do tema atingido")
        p.write_bytes(corpo)
    return registrar(url, arquivo, descricao, disponibilidade)


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(baixar(a[0], a[1], a[2], a[3] if len(a) > 3 else None), ensure_ascii=False, indent=1))
