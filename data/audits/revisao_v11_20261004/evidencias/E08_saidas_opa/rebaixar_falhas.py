"""E08 - repete o download dos documentos que vieram como página HTML do ENET (falha transitória do RAD).
Rodar da raiz do projeto, depois de baixar_documentos.py."""
import sys, time, subprocess
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from fontes_util import baixar, OUT, FONTES

docs = pl.read_csv(OUT / 'documentos_baixados.csv', infer_schema_length=0)
for r in docs.iter_rows(named=True):
    if not r['arquivo']:
        continue
    p = FONTES / r['arquivo']
    if p.read_bytes()[:4] == b'%PDF':
        continue
    for tent in range(4):
        time.sleep(2 + 3 * tent)
        baixar(r['url'], r['arquivo'], f"RAD/CVM {r['categoria']} - {r['ticker']} - {r['assunto'] or ''}", r['entrega'], force=True)
        if p.read_bytes()[:4] == b'%PDF':
            break
    ok = p.read_bytes()[:4] == b'%PDF'
    txt = FONTES / 'txt' / (p.stem + '.txt')
    if ok:
        subprocess.run(['pdftotext', '-layout', str(p), str(txt)], check=False)
    print(r['arquivo'], 'ok' if ok else 'AINDA HTML')
