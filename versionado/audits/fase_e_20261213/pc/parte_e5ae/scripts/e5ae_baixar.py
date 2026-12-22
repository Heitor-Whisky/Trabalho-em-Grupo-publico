"""E5ae: baixa os PDFs do IPE dos protocolos de protocolos.csv (autorizado pelo Heitor em 22/12/2026 01:08 UTC: "Pode baixar").
Dados não confiáveis: grava só bytes, nunca executa. 1 pedido por segundo no máximo; para se o C: tiver menos de 10 GB livres ou se a CVM responder 429/403. Retomável.
Uso: python -I e5ae_baixar.py <protocolos.csv> <pasta_ipe_zips> <destino>"""
import csv, glob, hashlib, io, re, shutil, sys, time, zipfile
from datetime import datetime, timezone
from pathlib import Path
import httpx
sys.stdout.reconfigure(encoding='utf-8')
PROT, IPE, DEST = sys.argv[1], sys.argv[2], Path(sys.argv[3])
DEST.mkdir(parents=True, exist_ok=True)
quer = {}
with open(PROT, encoding='utf-8') as f:
    for r in csv.DictReader(f):
        quer.setdefault(r['num_protocolo'], r)
links = {}
for z in sorted(glob.glob(IPE + '/ipe_cia_aberta_*.zip')):
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            with zf.open(n) as fh:
                for r in csv.DictReader(io.TextIOWrapper(fh, encoding='latin1'), delimiter=';'):
                    m = re.search(r'numProtocolo=(\d+)', r.get('Link_Download') or '')
                    if m and m.group(1) in quer:
                        links[m.group(1)] = r['Link_Download']
print('protocolos:', len(quer), '| com link:', len(links), '| sem link:', sorted(set(quer) - set(links)))
IDX = DEST / 'indice.csv'
feitos = set()
if IDX.exists():
    with open(IDX, encoding='utf-8') as f:
        feitos = {r['num_protocolo'] for r in csv.DictReader(f) if r['status'] == 'ok'}
novo = not IDX.exists()
fo = open(IDX, 'a', encoding='utf-8', newline='')
w = csv.DictWriter(fo, fieldnames=['num_protocolo', 'company_id', 'arquivo', 'tipo', 'bytes', 'sha256', 'http', 'status', 'url', 'baixado_em'])
if novo:
    w.writeheader()
UA = 'Mozilla/5.0 (compatible; marketdata-pesquisa-academica)'
host_ok = ('www.rad.cvm.gov.br',)
with httpx.Client(headers={'User-Agent': UA}, timeout=120, follow_redirects=True) as c:
    for p, url in sorted(links.items()):
        if p in feitos:
            continue
        if shutil.disk_usage(DEST).free / 1e9 < 10:
            print('PARADA: menos de 10 GB livres'); break
        if httpx.URL(url).host not in host_ok:
            print('host fora da lista', p, url); continue
        t0 = time.time(); st, http, b = 'erro', '', b''
        for k in range(3):
            try:
                r = c.get(url); http, b = r.status_code, r.content
                if http in (429, 403):
                    print('PARADA: CVM respondeu', http); fo.close(); sys.exit(2)
                if http == 200 and b:
                    st = 'ok'; break
            except Exception as ex:
                st = 'erro_rede:' + type(ex).__name__
            time.sleep(2 * (k + 1))
        tipo = 'pdf' if b[:4] == b'%PDF' else 'zip' if b[:4] == b'PK\x03\x04' else 'html' if b'<html' in b[:300].lower() else 'bin'
        nome = f'{p}.{tipo}' if st == 'ok' else ''
        if st == 'ok':
            (DEST / nome).write_bytes(b)
        w.writerow(dict(num_protocolo=p, company_id=quer[p]['company_id'], arquivo=nome, tipo=tipo, bytes=len(b), sha256=hashlib.sha256(b).hexdigest() if b else '', http=http,
                        status=st, url=url, baixado_em=datetime.now(timezone.utc).isoformat())); fo.flush()
        print(p, st, tipo, len(b), flush=True)
        time.sleep(max(0, 1.1 - (time.time() - t0)))
fo.close(); print('FIM')
