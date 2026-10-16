"""Utilitário de download com registro em fontes.json (url, arquivo, sha256, consultado_em UTC,
data_disponibilidade, descrição). Limite de 50 MB por arquivo, verificado pelo Content-Length e no corpo."""
import hashlib
import json
import datetime as dt
from pathlib import Path
import urllib.request

OUT = Path('data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa')
FONTES = OUT / 'fontes'
REG = OUT / 'fontes.json'
LIMIT = 50 * 1024 * 1024
UA = {'User-Agent': 'Mozilla/5.0 (pesquisa academica; leitura de documentos publicos)'}


def _load():
    return json.loads(REG.read_text(encoding='utf-8')) if REG.exists() else []


def _save(reg):
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding='utf-8')


def registrar(url, arquivo, descricao, data_disponibilidade=None):
    p = FONTES / arquivo
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    reg = [r for r in _load() if r['arquivo'] != f'fontes/{arquivo}']
    reg.append(dict(url=url, arquivo=f'fontes/{arquivo}', sha256=h, bytes=p.stat().st_size,
                    consultado_em=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    data_disponibilidade=data_disponibilidade, descricao=descricao))
    _save(reg)
    return h


def baixar(url, arquivo, descricao, data_disponibilidade=None, force=False, data=None, headers=None):
    FONTES.mkdir(parents=True, exist_ok=True)
    p = FONTES / arquivo
    if p.exists() and not force:
        if not any(r['arquivo'] == f'fontes/{arquivo}' for r in _load()):
            registrar(url, arquivo, descricao, data_disponibilidade)
        return p
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=120) as resp:
        n = resp.headers.get('Content-Length')
        if n and int(n) > LIMIT:
            raise RuntimeError(f'arquivo acima de 50 MB: {url} ({n})')
        body = resp.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise RuntimeError(f'arquivo acima de 50 MB: {url}')
    p.write_bytes(body)
    registrar(url, arquivo, descricao, data_disponibilidade)
    return p


def total_mb():
    return sum(r.get('bytes', 0) for r in _load()) / 1024 / 1024
