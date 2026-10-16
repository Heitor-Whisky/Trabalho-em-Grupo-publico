"""Baixa fontes públicas para fontes/ e registra cada download em fontes.json.

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/baixar.py URL ARQUIVO "descrição" [data_disponibilidade]

Se o arquivo já estiver registrado com o mesmo sha256 em disco, não baixa de novo
(use --forcar para baixar outra vez; o registro antigo é mantido e o novo é acrescentado).
Limite de 50 MB por arquivo e 300 MB no tema.
"""
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib, json, sys, urllib.request

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / 'fontes'
REGISTRO = PASTA / 'fontes.json'
LIMITE_ARQ = 50 * 1024 * 1024
LIMITE_TEMA = 300 * 1024 * 1024
UA = 'Mozilla/5.0 (pesquisa academica; leitura de fonte publica)'


def carregar():
    if REGISTRO.exists():
        return json.loads(REGISTRO.read_text(encoding='utf8'))
    return []


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def baixar(url, arquivo, descricao, data_disponibilidade=None, forcar=False):
    FONTES.mkdir(parents=True, exist_ok=True)
    reg = carregar()
    destino = FONTES / arquivo
    antigos = [r for r in reg if r['arquivo'] == f'fontes/{arquivo}']
    if antigos and destino.exists() and not forcar and sha256(destino) == antigos[-1]['sha256']:
        print('ja registrado', arquivo, antigos[-1]['sha256'])
        return antigos[-1]
    usado = sum(f.stat().st_size for f in FONTES.glob('*') if f.is_file())
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        cabec = dict(r.headers)
        dados = r.read(LIMITE_ARQ + 1)
    if len(dados) > LIMITE_ARQ:
        raise SystemExit(f'arquivo acima de 50 MB: {url}')
    if usado + len(dados) > LIMITE_TEMA:
        raise SystemExit('limite de 300 MB do tema excedido')
    destino.write_bytes(dados)
    modificado = cabec.get('Last-Modified')
    modificado_iso = parsedate_to_datetime(modificado).astimezone(timezone.utc).isoformat() if modificado else None
    item = {
        'url': url,
        'arquivo': f'fontes/{arquivo}',
        'sha256': hashlib.sha256(dados).hexdigest(),
        'bytes': len(dados),
        'consultado_em': datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        'data_disponibilidade': data_disponibilidade or modificado_iso,
        'http_last_modified': modificado_iso,
        'content_type': cabec.get('Content-Type'),
        'descricao': descricao,
    }
    reg.append(item)
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding='utf8')
    print('baixado', arquivo, item['sha256'], len(dados))
    return item


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--forcar']
    baixar(args[0], args[1], args[2], args[3] if len(args) > 3 else None, forcar='--forcar' in sys.argv)
