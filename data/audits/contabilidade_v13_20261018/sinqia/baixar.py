"""Baixa uma fonte pública para fontes/ e registra em fontes.json.

Campos registrados: url, arquivo, sha256, bytes, consultado_em (UTC), data_disponibilidade
(publicação do documento, quando houver) e descricao.

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E13b_eventos_comparabilidade_ampliacao/baixar.py URL NOME "descricao" [data_disponibilidade]

Domínios permitidos: CVM, B3, sites de RI das companhias (e a hospedagem de arquivos de RI mziq),
Diário Oficial e órgãos públicos. Limite de 50 MB por arquivo e 300 MB no tema. Cópia do baixar.py do E13b (curadorias da v12 e da v12.1; aqui, a conferência do total do FCO da Sinqia no ITR 112664, v13) com as pastas deste levantamento
(fontes/ e fontes.json desta pasta); o E13 não é alterado.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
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
    "mziq.com",
    "in.gov.br",
    "allos.com.br",
    "ri.allos.com.br",
)
UA = {"User-Agent": "Mozilla/5.0 (pesquisa academica; conferência da Sinqia v13)"}


def _carregar() -> list[dict]:
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []


def registrar(entrada: dict) -> None:
    dados = [d for d in _carregar() if d.get("arquivo") != entrada["arquivo"]]
    dados.append(entrada)
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def total_tema() -> int:
    return sum(p.stat().st_size for p in FONTES.glob("*") if p.is_file())


def baixar(url: str, nome: str, descricao: str, data_disp: str | None = None,
           reaproveitar: bool = True) -> Path:
    host = urlparse(url).hostname or ""
    if not any(host == d or host.endswith("." + d) for d in PERMITIDOS):
        raise SystemExit(f"domínio não permitido: {host}")
    FONTES.mkdir(parents=True, exist_ok=True)
    destino = FONTES / nome
    if reaproveitar and destino.exists() and any(d.get("arquivo") == f"fontes/{nome}" for d in _carregar()):
        return destino
    if total_tema() > LIMITE_TEMA:
        raise SystemExit("limite de 300 MB do tema atingido")
    consultado = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    for tentativa in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=180, stream=True)
            r.raise_for_status()
            break
        except requests.RequestException:
            if tentativa == 3:
                raise
            time.sleep(5 * (tentativa + 1))
    h = hashlib.sha256()
    tamanho = 0
    with destino.open("wb") as f:
        for bloco in r.iter_content(1 << 16):
            tamanho += len(bloco)
            if tamanho > LIMITE:
                f.close()
                destino.unlink()
                raise SystemExit("arquivo acima de 50 MB")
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


def eh_pagina_de_erro(caminho: Path) -> bool:
    """O frmDownloadDocumento do RAD devolve uma página HTML de ~4 KB quando não entrega o arquivo."""
    if not caminho.exists():
        return False
    cabeca = caminho.read_bytes()[:400].lstrip()
    return caminho.stat().st_size < 10_000 and cabeca[:15].lower().startswith((b"<!doctype html", b"<html"))


def baixar_visualizador_ipe(num_protocolo: str, nome: str, descricao: str, data_disp: str | None = None,
                            reaproveitar: bool = True) -> Path:
    """Via alternativa do RAD/CVM para documentos IPE que o frmDownloadDocumento não entrega.

    A página pública frmExibirArquivoIPEExterno.aspx?NumeroProtocoloEntrega=<n> chama, sem captcha
    (hdnHabilitaCaptcha = N), o método POST frmExibirArquivoIPEExterno.aspx/ExibirPDF, que devolve o PDF
    em base64 no campo "d". O arquivo gravado é o PDF decodificado; a URL registrada é a da página.
    """
    import base64

    pagina = f"https://www.rad.cvm.gov.br/ENET/frmExibirArquivoIPEExterno.aspx?NumeroProtocoloEntrega={num_protocolo}"
    FONTES.mkdir(parents=True, exist_ok=True)
    destino = FONTES / nome
    if (reaproveitar and destino.exists() and not eh_pagina_de_erro(destino)
            and any(d.get("arquivo") == f"fontes/{nome}" for d in _carregar())):
        return destino
    if total_tema() > LIMITE_TEMA:
        raise SystemExit("limite de 300 MB do tema atingido")
    consultado = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    s = requests.Session()
    s.headers.update(UA)
    s.get(pagina, timeout=120)
    r = s.post("https://www.rad.cvm.gov.br/ENET/frmExibirArquivoIPEExterno.aspx/ExibirPDF",
               json={"codigoInstituicao": "1", "numeroProtocolo": str(num_protocolo), "token": "", "versaoCaptcha": ""},
               headers={"Referer": pagina}, timeout=180)
    r.raise_for_status()
    resposta = r.json().get("d") or ""
    try:
        dados = base64.b64decode(resposta, validate=True)
    except ValueError:
        dados = b""
    if not dados.startswith(b"%PDF"):
        print(f"{nome}: visualizador sem PDF para o protocolo {num_protocolo}: {resposta[:200]!r}")
        return None
    if len(dados) > LIMITE:
        raise SystemExit("arquivo acima de 50 MB")
    destino.write_bytes(dados)
    h = hashlib.sha256(dados).hexdigest()
    registrar({
        "url": pagina,
        "arquivo": f"fontes/{nome}",
        "sha256": h,
        "bytes": len(dados),
        "consultado_em": consultado,
        "data_disponibilidade": data_disp,
        "descricao": descricao + " [PDF obtido pelo método POST ExibirPDF da página pública de exibição do RAD]",
        "content_type": "application/pdf",
    })
    print(f"{nome}: {len(dados)} bytes (visualizador), sha256 {h}")
    return destino


if __name__ == "__main__":
    a = sys.argv[1:]
    baixar(a[0], a[1], a[2], a[3] if len(a) > 3 else None)
