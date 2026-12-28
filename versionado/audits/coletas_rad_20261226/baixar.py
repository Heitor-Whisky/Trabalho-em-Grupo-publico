"""Baixa do RAD, um por vez e devagar, os PDFs de uma lista da coleta 6b. Não abre nem executa nada.

Uso: python -I baixar.py <lista.csv> <pasta de saída> <registro.csv> [pausa em segundos entre os pedidos; sem ela, 4]
Para na primeira recusa (HTTP 403 ou 429, página de bloqueio, resposta que não é PDF, ZIP nem Word antigo (.doc) com marca de bloqueio) e não tenta de novo:
nesse caso o resto da lista vai ao PC. A página que veio no lugar do documento fica em paginas/, ao lado do registro.
A página de download do próprio RAD, em branco (título "ENET Download de Documento", sem texto visível e sem marca de bloqueio fora do script comum do
Cloudflare), é falha do site: registra, espera e segue; três falhas seguidas param. Rodar outra vez pede de novo só o que não veio. Pode ser retomado: o que já está "ok" no registro não é pedido outra vez.
"""
import csv, hashlib, html, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
LISTA, F, REG = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
F.mkdir(parents=True, exist_ok=True)
BLOQUEIO = ('captcha', 'robot', 'robô', 'acesso negado', 'access denied', 'bloquead', 'blocked', 'too many requests', 'challenge')
SCRIPT_COMUM = '/cdn-cgi/challenge-platform/scripts/jsd/main.js'  # o Cloudflare o põe em página comum; não é a tela de verificação


def marcas(b):
    """As marcas de bloqueio da página; None quando ela é a página de download do RAD em branco."""
    t = b[:20000].decode('utf-8', 'replace').lower()
    achadas = [k for k in BLOQUEIO if k in t]
    titulo = re.search(r'<title[^>]*>(.*?)</title>', t, re.S)
    visivel = re.sub(r'<title.*?</title>|<script.*?</script>|<style.*?</style>|<!--.*?-->|<[^>]*>', ' ', t, flags=re.S)
    em_branco = (len(b) < 20000 and titulo and titulo[1].strip() == 'enet download de documento' and not html.unescape(visivel).strip()
                 and not [k for k in BLOQUEIO if k in t.replace(SCRIPT_COMUM, '')])
    return None if em_branco else achadas


PAUSA, TETO_TOTAL, TETO_ARQ = max(4, int(sys.argv[4]) if len(sys.argv) > 4 else 4), 6_000_000_000, 80_000_000
COLS = ['protocolo', 'arquivo', 'bytes', 'sha256', 'assinatura', 'baixado_em', 'status', 'link']
velhos = list(csv.DictReader(open(REG, encoding='utf-8'))) if REG.exists() else []
feitos = {r['link'] for r in velhos if r['status'] in ('ok', 'truncado')}
total = sum(int(r['bytes'] or 0) for r in velhos if r['status'] == 'ok')
novo = not REG.exists(); falhas = 0
with open(REG, 'a', encoding='utf-8', newline='') as h:
    w = csv.DictWriter(h, COLS)
    if novo: w.writeheader()
    def grava(l, st, b=b'', nome='', ass=''):
        w.writerow({'protocolo': l['protocolo'], 'arquivo': nome, 'bytes': len(b) or '', 'sha256': hashlib.sha256(b).hexdigest() if b else '',
                    'assinatura': ass, 'baixado_em': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'status': st, 'link': l['link']}); h.flush()
    for l in csv.DictReader(open(LISTA, encoding='utf-8')):
        if l['link'] in feitos: continue
        u = urlparse(l['link'])
        if u.scheme != 'https' or u.hostname != 'www.rad.cvm.gov.br': sys.exit('host inesperado: ' + l['link'])
        if total >= TETO_TOTAL: sys.exit('teto de disco')
        try:
            with urllib.request.urlopen(urllib.request.Request(l['link'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
                if urlparse(r.url).hostname != 'www.rad.cvm.gov.br': sys.exit('PAREI: redirecionado para outro host')
                b = r.read(TETO_ARQ + 1)
        except urllib.error.HTTPError as e:
            grava(l, f'http_{e.code}')
            if e.code in (401, 403, 407, 429, 503): sys.exit(f'PAREI: recusa HTTP {e.code}')
            falhas += 1
            if falhas >= 3: sys.exit('PAREI: três falhas seguidas')
            time.sleep(max(30, 2 * PAUSA)); continue
        except OSError as e:
            grava(l, 'erro: ' + str(e)[:80]); falhas += 1
            if falhas >= 3: sys.exit('PAREI: três falhas seguidas')
            time.sleep(max(30, 2 * PAUSA)); continue
        ass = 'pdf' if b[:5] == b'%PDF-' else 'zip' if b[:2] == b'PK' else 'doc' if b[:8] == bytes.fromhex('d0cf11e0a1b11ae1') else 'html' if b.lstrip()[:1] == b'<' else 'outra'
        if ass in ('html', 'outra'):
            (REG.parent / 'paginas').mkdir(exist_ok=True); (REG.parent / 'paginas' / (l['protocolo'] + '_' + hashlib.sha256(b).hexdigest()[:12] + '.txt')).write_bytes(b)  # guarda a página, para ler a causa
            marca = marcas(b)
            grava(l, 'pagina_em_branco' if marca is None else 'bloqueio' if marca else 'sem_arquivo', b, '', ass)
            if marca: sys.exit('PAREI: página com marca de bloqueio: ' + ', '.join(marca))
            falhas += 1
            if falhas >= 3: sys.exit('PAREI: três respostas sem documento seguidas')
            time.sleep(max(30 if marca is None else 15, 2 * PAUSA)); continue
        falhas = 0
        st = 'acima_do_teto' if len(b) > TETO_ARQ else 'truncado' if ass == 'pdf' and b'%%EOF' not in b[-2048:] else 'ok'
        nome = ''
        if st == 'ok':
            nome = hashlib.sha256(b).hexdigest()[:24] + '.' + ass
            (F / nome).write_bytes(b); total += len(b)
        grava(l, st, b, nome, ass)
        time.sleep(PAUSA)
print('fim da lista; bytes', total)
