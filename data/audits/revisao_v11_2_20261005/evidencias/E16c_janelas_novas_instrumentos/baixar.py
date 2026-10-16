# -*- coding: utf-8 -*-
"""Baixa uma fonte pública para fontes/ e registra em fontes.json (url, arquivo, sha256,
consultado_em UTC, data_disponibilidade, descrição). Não baixa de novo se o arquivo já existe.

Uso (da raiz do projeto):
    python .../E16c_janelas_novas_instrumentos/baixar.py URL NOME_ARQUIVO "descrição" [data_disponibilidade]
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
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11.2 E16c)"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def registrar(url, arquivo, descricao, disponibilidade=None):
    reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else []
    p = FONTES / arquivo
    item = {"url": url, "arquivo": f"fontes/{arquivo}", "sha256": sha256(p), "bytes": p.stat().st_size,
            "consultado_em": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_disponibilidade": disponibilidade, "descricao": descricao}
    reg = [r for r in reg if r["arquivo"] != item["arquivo"]] + [item]
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    return item


def baixar(url, arquivo, descricao, disponibilidade=None, data=None):
    FONTES.mkdir(parents=True, exist_ok=True)
    p = FONTES / arquivo
    if p.exists() and p.suffix == ".pdf" and p.read_bytes()[:5] != b"%PDF-":
        p.unlink()  # resposta HTML do ENET (falha transitória): tenta de novo
    if not p.exists():
        for tentativa in range(4):
            try:
                req = urllib.request.Request(url, headers=UA, data=data)
                with urllib.request.urlopen(req, timeout=120) as r:
                    corpo = r.read(LIMITE + 1)
                if p.suffix == ".pdf" and corpo[:5] != b"%PDF-" and tentativa < 3:
                    time.sleep(3 * (tentativa + 1))
                    continue
                break
            except OSError:
                if tentativa == 3:
                    raise
                time.sleep(5 * (tentativa + 1))
        if len(corpo) > LIMITE:
            raise RuntimeError(f"arquivo acima de 50 MB: {url}")
        p.write_bytes(corpo)
    return registrar(url, arquivo, descricao, disponibilidade)


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(baixar(a[0], a[1], a[2], a[3] if len(a) > 3 else None), ensure_ascii=False, indent=1))
