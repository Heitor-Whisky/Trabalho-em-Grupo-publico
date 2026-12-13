"""Baixa documentos do IPE (RAD) por protocolo para uma pasta própria. Dados não confiáveis: grava os bytes e o sha256, nunca abre nem executa.
Uso: python -I q1_baixar_ipe.py <pasta> <protocolo:sequencia:versao:rotulo> ..."""
import hashlib, sys, time, csv
from datetime import datetime, timezone
from pathlib import Path
import httpx
D = Path(sys.argv[1]); D.mkdir(exist_ok=True)
URL = 'https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo={}&numSequencia={}&numVersao={}'
idx = D / 'indice.csv'; novo = not idx.exists(); f = open(idx, 'a', encoding='utf-8', newline=''); w = csv.writer(f)
if novo: w.writerow(['protocolo', 'sequencia', 'versao', 'rotulo', 'arquivo', 'bytes', 'sha256', 'tipo', 'http', 'baixado_em'])
c = httpx.Client(timeout=120, follow_redirects=True, headers={'User-Agent': 'Mozilla/5.0'})
for a in sys.argv[2:]:
    p, s, v, rot = a.split(':', 3)
    r = c.get(URL.format(p, s, v)); b = r.content
    tipo = 'pdf' if b[:4] == b'%PDF' else 'zip' if b[:2] == b'PK' else 'outro'
    nome = f'{p}.{tipo if tipo != "outro" else "bin"}'; (D / nome).write_bytes(b)
    w.writerow([p, s, v, rot, nome, len(b), hashlib.sha256(b).hexdigest(), tipo, r.status_code, datetime.now(timezone.utc).isoformat()]); f.flush()
    print(p, rot, r.status_code, tipo, len(b)); time.sleep(1.5)
