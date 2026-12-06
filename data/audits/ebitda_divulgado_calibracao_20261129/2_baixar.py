"""Baixa do RAD os documentos de documentos_candidatos.csv. Nao abre nem executa nada. Uso: python -I 2_baixar.py <piloto|titulares|reservas>"""
import csv, hashlib, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
S = Path(__file__).resolve().parent; H = S/'respostas_html'; H.mkdir(exist_ok=True)
if sys.argv[1] == 'piloto': F, REG = S/'fontes', S/'downloads.csv'
else: F, REG = Path('C:/motor_execucoes/ebitda_divulgado_20261129')/sys.argv[1], S/f'downloads_{sys.argv[1]}.csv'  # fora do OneDrive
F.mkdir(parents=True, exist_ok=True)
BLOQUEIO = ('captcha', 'robot', 'robô', 'acesso negado', 'access denied', 'bloquead', 'blocked', 'too many requests', 'cloudflare', 'challenge')
TETO_TOTAL, TETO_ARQ = 2_000_000_000, 80_000_000
modo = sys.argv[1]; linhas = list(csv.DictReader(open(S/'documentos_candidatos.csv', encoding='utf-8-sig')))
if modo == 'piloto':  # primeiro exercicio de reserva de cada estrato que tenha press-release
    vistos, alvo = set(), set()
    ordem = [r for r in csv.DictReader(open(S/'amostra.csv', encoding='utf-8-sig')) if r['papel'] == 'reserva']
    com = {(l['company_id'], l['exercicio']) for l in linhas if l['tipo'] == 'Press-release'}
    for r in sorted(ordem, key=lambda r: int(r['ordem_no_estrato'])):
        c = (r['company_id'], r['reference_date'][:4])
        if r['estrato'] not in vistos and c in com: vistos.add(r['estrato']); alvo.add(c)
    linhas = [l for l in linhas if (l['company_id'], l['exercicio']) in alvo]
else:
    linhas = [l for l in linhas if l['papel'] == {'titulares': 'titular', 'reservas': 'reserva'}[modo]]
# o release do trimestre seguinte (referencia a partir de 31/03) nao serve para o exercicio; a lista de candidatos nao muda
# Excecao (F1, 29/11/2026, antes de abrir titulares): sem assunto e sem release em 31/12, o indice nao permite excluir. So o PDF diz o periodo
tem_3112 = {(l['company_id'], l['exercicio'], l['tipo']) for l in linhas if l['referencia_ipe'] == f"{l['exercicio']}-12-31"}
linhas = [l for l in linhas if not (l['tipo'] == 'Press-release' and l['referencia_ipe'] >= f"{int(l['exercicio'])+1}-03-31")
          or (not l['assunto'].strip() and (l['company_id'], l['exercicio'], l['tipo']) not in tem_3112)]
print('a baixar', len(linhas))
feitos = {r['link'] for r in csv.DictReader(open(REG, encoding='utf-8'))if r['status'] == 'ok'} if REG.exists() else set()
total = sum(p.stat().st_size for p in F.iterdir()); novo = not REG.exists(); falhas = vazias = 0
with open(REG, 'a', encoding='utf-8', newline='') as h:
    w = csv.writer(h)
    if novo: w.writerow(['protocolo', 'arquivo', 'bytes', 'sha256', 'tipo_conteudo', 'assinatura', 'baixado_em', 'status', 'link'])
    for l in linhas:
        if l['link'] in feitos: continue
        u = urlparse(l['link'])
        if u.scheme != 'https' or u.hostname != 'www.rad.cvm.gov.br': sys.exit('host inesperado: ' + l['link'])
        if total >= TETO_TOTAL: sys.exit('teto de 2 GB')
        tentativa = 0; marca = []
        try:
          while True:
            with urllib.request.urlopen(urllib.request.Request(l['link'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
                if urlparse(r.url).hostname != 'www.rad.cvm.gov.br': sys.exit('redirecionado para outro host')
                tc = r.headers.get('Content-Type', ''); b = r.read(TETO_ARQ + 1)
            if b[:5] == b'%PDF-' and b'%%EOF' not in b[-2048:] and tentativa == 0:  # PDF cortado: tenta de novo uma vez
                tentativa += 1; time.sleep(15); continue
            if b'DownloadDocumento.svc is unavailable' in b[:400] and tentativa == 0:  # a CVM pede para voltar mais tarde
                print('servico da CVM indisponivel - espero 5 min', flush=True); tentativa += 1; time.sleep(300); continue
            if b.lstrip()[:1] != b'<': break
            (H/(hashlib.sha256(l['link'].encode()).hexdigest()[:16] + f'_{tentativa}_{int(time.time())}.txt')).write_bytes(b)  # so texto, nunca aberto num navegador
            txt = b.decode('utf-8', 'replace').lower(); marca = [k for k in BLOQUEIO if k in txt]
            if marca: print('marca de bloqueio:', marca)
            if marca or tentativa == 1: break
            tentativa += 1; time.sleep(15)
        except OSError as e:
            if getattr(e, 'code', None) in (403, 429): sys.exit(f'HTTP {e.code}: bloqueio, parei')
            w.writerow([l['protocolo'], '', '', '', '', '', datetime.now(timezone.utc).isoformat(), 'erro: ' + str(e)[:100], l['link']]); h.flush(); falhas += 1
            if falhas >= 3: sys.exit('tres falhas seguidas: parei')
            time.sleep(5); continue
        falhas = 0
        ass = 'pdf' if b[:5] == b'%PDF-' else 'zip' if b[:2] == b'PK' else 'html' if b.lstrip()[:1] == b'<' else 'outra'
        if len(b) > TETO_ARQ: st = 'acima_do_teto'
        elif ass == 'html': st = 'html_bloqueio' if marca else 'sem_arquivo'
        elif ass == 'outra': st = 'resposta_inesperada'
        elif ass == 'pdf' and b'%%EOF' not in b[-2048:]: st = 'truncado'
        else: st = 'ok'
        nome = ''
        if st == 'ok':
            nome = ''.join(c for c in (l['protocolo'] or hashlib.sha256(l['link'].encode()).hexdigest()[:16]) if c.isalnum() or c in '-_') + {'pdf': '.pdf', 'zip': '.zip'}.get(ass, '.bin')
            if (F/nome).exists() and hashlib.sha256((F/nome).read_bytes()).hexdigest() != hashlib.sha256(b).hexdigest():  # mesmo protocolo, outro arquivo
                nome = nome.rsplit('.', 1)[0] + '_' + hashlib.sha256(l['link'].encode()).hexdigest()[:8] + '.' + nome.rsplit('.', 1)[1]
            (F/nome).write_bytes(b); total += len(b)
        w.writerow([l['protocolo'], nome, len(b), hashlib.sha256(b).hexdigest(), tc, ass, datetime.now(timezone.utc).isoformat(), st, l['link']]); h.flush()
        print(l['company_id'], l['exercicio'], l['estrato'], l['tipo'], len(b), ass, st, flush=True)
        if st == 'resposta_inesperada':
            (H/(hashlib.sha256(l['link'].encode()).hexdigest()[:16] + f'_inesperada_{int(time.time())}.txt')).write_bytes(b[:200000])
            sys.exit('resposta que nao e PDF, ZIP nem HTML: parei')
        if st == 'html_bloqueio': sys.exit('pagina com marca de bloqueio: parei')
        vazias = vazias + 1 if st == 'sem_arquivo' else 0
        if vazias >= 3: sys.exit('tres paginas vazias seguidas: parei')
        time.sleep(3)
print('total em disco', total)
