"""E12 Fictor/Atom: downloads de fontes públicas registrados em fontes.json.

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/baixar.py fre
    python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/baixar.py url <url> <arquivo> "<descricao>" [data_disponibilidade]
Downloads já presentes (mesmo arquivo) não são repetidos; o registro é idempotente.
"""
from pathlib import Path
import datetime, hashlib, json, sys, time

import requests

PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')
FONTES = PASTA / 'fontes'
REGISTRO = PASTA / 'fontes.json'
LIMITE = 50 * 1024 * 1024
LIMITE_TEMA = 300 * 1024 * 1024
UA = {'User-Agent': 'Mozilla/5.0 (pesquisa academica; leitura de fontes publicas)'}


def carregar():
    if REGISTRO.exists():
        return json.loads(REGISTRO.read_text(encoding='utf8'))
    return []


def salvar(reg):
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding='utf8')


def total_baixado():
    return sum(p.stat().st_size for p in FONTES.rglob('*') if p.is_file())


def baixar(url, arquivo, descricao, data_disponibilidade=None, metodo='GET', dados=None, sobrescrever=False):
    FONTES.mkdir(parents=True, exist_ok=True)
    destino = FONTES / arquivo
    reg = carregar()
    if destino.exists() and not sobrescrever and any(r['arquivo'] == f'fontes/{arquivo}' for r in reg):
        return destino
    if total_baixado() > LIMITE_TEMA:
        raise RuntimeError('limite de 300 MB do tema atingido')
    for tentativa in range(3):
        try:
            if metodo == 'POST':
                r = requests.post(url, data=dados, headers=UA, timeout=(20, 180))
            else:
                r = requests.get(url, headers=UA, timeout=(20, 180), stream=True)
            r.raise_for_status()
            corpo = r.content
            break
        except Exception as exc:  # noqa: BLE001
            if tentativa == 2:
                raise
            time.sleep(3)
    if len(corpo) > LIMITE:
        raise RuntimeError(f'{arquivo}: {len(corpo)} bytes > 50 MB')
    destino.write_bytes(corpo)
    entrada = {
        'url': url if metodo == 'GET' else f'{url} [POST {json.dumps(dados, ensure_ascii=False)}]',
        'arquivo': f'fontes/{arquivo}',
        'sha256': hashlib.sha256(corpo).hexdigest(),
        'bytes': len(corpo),
        'consultado_em': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'data_disponibilidade': data_disponibilidade,
        'descricao': descricao,
        'content_type': r.headers.get('Content-Type'),
        'last_modified': r.headers.get('Last-Modified'),
    }
    reg = [x for x in reg if x['arquivo'] != entrada['arquivo']] + [entrada]
    salvar(reg)
    print(arquivo, len(corpo), entrada['sha256'][:12], flush=True)
    return destino


def atualizar(arquivo, **campos):
    reg = carregar()
    for r in reg:
        if r['arquivo'] == f'fontes/{arquivo}':
            r.update(campos)
    salvar(reg)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'fre':
        for ano in range(2018, 2027):
            u = f'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_{ano}.zip'
            baixar(u, f'fre_cia_aberta_{ano}.zip',
                   f'CVM dados abertos: FRE de {ano} (todas as companhias; índice e tabelas estruturadas)')
    elif cmd == 'url':
        baixar(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else None)
