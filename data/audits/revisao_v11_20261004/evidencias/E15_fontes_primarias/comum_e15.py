"""Funcoes comuns da evidencia E15 (fontes primarias de proventos).

Grava somente dentro da pasta E15_fontes_primarias. Reexecutavel a partir da
raiz do projeto: python data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/<script>.py
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import requests

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
TRECHOS = PASTA / "trechos"
REGISTRO = PASTA / "fontes.json"
LIMITE_ARQUIVO = 50 * 1024 * 1024
LIMITE_TEMA = 300 * 1024 * 1024
UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126 Safari/537.36"
    )
}
POPPLER_PADRAO = Path(
    r"C:\Users\hcarr\AppData\Local\Microsoft\WinGet\Packages"
    r"\oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\poppler-25.07.0\Library\bin\pdftotext.exe"
)


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def agora_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def carregar_registro() -> list[dict]:
    if REGISTRO.exists():
        return json.loads(REGISTRO.read_text(encoding="utf-8"))
    return []


def salvar_registro(itens: list[dict]) -> None:
    itens = sorted(itens, key=lambda d: d["arquivo"])
    REGISTRO.write_text(json.dumps(itens, ensure_ascii=False, indent=2), encoding="utf-8")


def total_baixado() -> int:
    return sum(p.stat().st_size for p in FONTES.glob("*") if p.is_file())


def baixar(url: str, arquivo: str, descricao: str, data_disponibilidade: str | None,
           extras: dict | None = None, rebaixar: bool = False) -> dict:
    """Baixa url para fontes/arquivo (se ainda nao existir) e atualiza fontes.json."""
    FONTES.mkdir(parents=True, exist_ok=True)
    destino = FONTES / arquivo
    registro = carregar_registro()
    anterior = next((d for d in registro if d["arquivo"] == f"fontes/{arquivo}"), None)
    meta_http: dict = {}
    if rebaixar or not destino.exists():
        resp = requests.get(url, headers=UA, timeout=180, stream=True)
        resp.raise_for_status()
        dados = b""
        for bloco in resp.iter_content(1 << 16):
            dados += bloco
            if len(dados) > LIMITE_ARQUIVO:
                raise RuntimeError(f"{url}: excede 50 MB")
        if total_baixado() + len(dados) > LIMITE_TEMA:
            raise RuntimeError("limite de 300 MB do tema excedido")
        destino.write_bytes(dados)
        consultado = agora_utc()
        meta_http = {
            k.lower(): v for k, v in resp.headers.items()
            if k.lower() in ("content-type", "content-length", "content-disposition", "last-modified")
        }
        meta_http["status"] = resp.status_code
        meta_http["url_final"] = resp.url
    else:
        consultado = anterior["consultado_em"] if anterior else agora_utc()
        meta_http = anterior.get("http", {}) if anterior else {}
    item = {
        "url": url,
        "arquivo": f"fontes/{arquivo}",
        "bytes": destino.stat().st_size,
        "sha256": sha256(destino),
        "consultado_em": consultado,
        "data_disponibilidade": data_disponibilidade,
        "descricao": descricao,
        "http": meta_http,
    }
    if extras:
        item.update(extras)
    registro = [d for d in registro if d["arquivo"] != item["arquivo"]] + [item]
    salvar_registro(registro)
    return item


def _poppler(nome: str) -> str | None:
    exe = shutil.which(nome)
    if exe:
        return exe
    alt = POPPLER_PADRAO.with_name(f"{nome}.exe")
    return str(alt) if alt.exists() else None


def separar_pagina(pdf: Path, pagina_1: int, destino: Path) -> bool:
    """Grava a pagina (1-based) como PDF de uma pagina (pdfseparate). False se indisponivel."""
    exe = _poppler("pdfseparate")
    if exe is None:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([exe, "-f", str(pagina_1), "-l", str(pagina_1), str(pdf), str(destino)],
                   capture_output=True, check=True)
    return destino.exists()


def texto_paginas(pdf: Path) -> list[str]:
    """Texto por pagina (pdftotext -layout; paginas separadas por form feed)."""
    exe = _poppler("pdftotext")
    if exe is None:
        raise RuntimeError("pdftotext (poppler) nao encontrado")
    out = subprocess.run([exe, "-layout", "-enc", "UTF-8", str(pdf), "-"],
                         capture_output=True, check=True)
    texto = out.stdout.decode("utf-8", errors="replace")
    paginas = texto.split("\f")
    if paginas and not paginas[-1].strip():
        paginas = paginas[:-1]
    return paginas
