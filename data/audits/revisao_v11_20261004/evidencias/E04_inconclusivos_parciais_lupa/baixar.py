"""Baixa uma fonte pública e registra em fontes.json (url, arquivo, sha256, consultado_em, data_disponibilidade, descricao).

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa/baixar.py URL NOME_ARQUIVO "descricao" [data_disponibilidade]

Domínios permitidos: CVM, B3, sites de RI das companhias do E04, órgãos públicos. Limites: 50 MB por arquivo, 300 MB no tema.
Reaproveita o arquivo já baixado quando o mesmo nome já está registrado (não baixa de novo).
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
REGISTRO = PASTA / "fontes.json"
LIMITE = 50 * 1024 * 1024
LIMITE_TEMA = 300 * 1024 * 1024
PERMITIDOS = (
    "cvm.gov.br",
    "b3.com.br",
    "mziq.com",  # hospedagem de arquivos de RI
    "bradespar.com.br", "csn.com.br", "valid.com", "triunfo.com", "grendene.com.br", "cyrela.com.br", "mahle.com.br",
    "helbor.com.br", "lupatech.com.br",
    "in.gov.br",
)
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; revisao v11)"}


def carregar() -> list:
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []


def registrar(entrada: dict) -> None:
    dados = [d for d in carregar() if d.get("arquivo") != entrada["arquivo"]]
    dados.append(entrada)
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def baixar(url: str, nome: str, descricao: str, data_disp: str | None = None, metodo: str = "GET", corpo: dict | None = None,
           refazer: bool = False) -> Path:
    destino = FONTES / nome
    if not refazer and destino.exists() and any(d.get("arquivo") == f"fontes/{nome}" for d in carregar()):
        return destino
    host = urlparse(url).hostname or ""
    if not any(host == d or host.endswith("." + d) for d in PERMITIDOS):
        raise SystemExit(f"domínio não permitido: {host}")
    usado = sum(d.get("bytes", 0) for d in carregar())
    FONTES.mkdir(parents=True, exist_ok=True)
    consultado = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if metodo == "POST":
        r = requests.post(url, data=corpo, headers=UA, timeout=120, stream=True)
    else:
        r = requests.get(url, headers=UA, timeout=120, stream=True)
    r.raise_for_status()
    h = hashlib.sha256()
    tamanho = 0
    with destino.open("wb") as f:
        for bloco in r.iter_content(1 << 16):
            tamanho += len(bloco)
            if tamanho > LIMITE or usado + tamanho > LIMITE_TEMA:
                f.close()
                destino.unlink()
                raise SystemExit("arquivo acima de 50 MB ou tema acima de 300 MB")
            h.update(bloco)
            f.write(bloco)
    registrar({
        "url": url,
        "arquivo": f"fontes/{nome}",
        "sha256": h.hexdigest(),
        "bytes": tamanho,
        "consultado_em": consultado,
        "data_disponibilidade": data_disp,
        "descricao": descricao,
        "content_type": r.headers.get("Content-Type"),
    })
    print(f"{nome}: {tamanho} bytes, sha256 {h.hexdigest()}")
    return destino


if __name__ == "__main__":
    a = sys.argv[1:]
    baixar(a[0], a[1], a[2], a[3] if len(a) > 3 else None)
