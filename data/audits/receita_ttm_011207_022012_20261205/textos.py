"""Text of every PDF inside the downloaded filings (also those embedded in XML), for reading only. python -I textos.py <pasta dos pacotes> <fontes.json> <pasta de saída>
PDFs are written to the output folder as data and passed to pdftotext; nothing is executed."""
import base64, io, json, re, subprocess, sys, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
D, REG, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
for f in json.loads(REG.read_text('utf8')):
    n, pdfs = f['sequencia'], []
    def walk(b, depth=0):
        for i in zipfile.ZipFile(io.BytesIO(b)).infolist():
            c = zipfile.ZipFile(io.BytesIO(b)).read(i)
            if c.startswith(b'PK\x03\x04') and depth < 2: walk(c, depth + 1)
            elif c.startswith(b'%PDF'): pdfs.append(c)
            elif i.filename.lower().endswith('.xml'):
                for m in re.finditer(rb'JVBERi[0-9A-Za-z+/=\s]{2000,}', c):
                    try: pdfs.append(base64.b64decode(re.sub(rb'\s', b'', m.group(0))))
                    except Exception as e: print(n, 'embedded pdf not decoded', repr(e)[:80])
    walk((D / f['arquivo']).read_bytes())
    texts = []
    for k, c in enumerate(pdfs):
        p = OUT / f'{n}_{k}.pdf'
        p.write_bytes(c)
        r = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-layout', str(p), '-'], capture_output=True)
        texts.append(r.stdout.decode('utf8', 'replace'))
        p.unlink()
    best = max(texts, key=len, default='')
    (OUT / f'{n}.txt').write_text('\n\f=====PDF=====\n'.join(texts), 'utf8')
    print(f['company_id'][-6:], n, 'pdfs', len(pdfs), 'chars', [len(t) for t in texts][:8])
