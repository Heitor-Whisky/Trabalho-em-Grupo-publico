"""E5v: extrai de um zip ENET (ITR/DFP/FRE, zip aninhado) os XML de composição/tesouraria e os anexos (PDF em base64) para uma pasta própria,
e procura trechos sobre tesouraria, cancelamento e grupamento. Rodar com python -I. Uso: ler_anexos.py <zip> <pasta_saida>"""
import zipfile, io, sys, re, base64
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
Z, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
KW = re.compile(r'(tesouraria|cancelamento|cancelad|grupamento|agrupamento|1\.300\.000|2\.804\.400|16\.108\.800|15\.508\.800|267\.161\.334|283\.270\.134)', re.I)
def walk(zf, pref=''):
    for n in zf.namelist():
        b = zf.read(n)
        if b[:2] == b'PK':
            try:
                yield from walk(zipfile.ZipFile(io.BytesIO(b)), pref + n + '/'); continue
            except zipfile.BadZipFile:
                pass
        yield pref + n, b
def trechos(nome, txt, lim=40):
    t = re.sub(r'\s+', ' ', txt); vistos = 0
    for m in KW.finditer(t):
        print(f'  [{nome}] ...{t[max(0, m.start()-250):m.end()+350]}...'); vistos += 1
        if vistos >= lim: break
pdfs = []
for n, b in walk(zipfile.ZipFile(Z)):
    base = n.split('/')[-1]
    if base.lower().endswith('.pdf'):
        f = O / base; f.write_bytes(b); pdfs.append(f); continue
    if not base.lower().endswith('.xml'): continue
    t = b.decode('utf-8', 'ignore')
    if re.search(r'Tesouraria|Composicao', base):
        for m in re.finditer(r'<(QuantidadeAcao\w*|CodigoEscalaQuantidade|Quantidade\w*Tesouraria\w*|DataMovimentacao\w*|DescricaoMovimentacao\w*|Valor\w*Tesouraria\w*)>([^<]*)<', t):
            print(f'  {base} {m.group(1)} = {m.group(2)}')
    for m in re.finditer(r'>([A-Za-z0-9+/=\r\n]{4000,})<', t):
        try:
            raw = base64.b64decode(m.group(1))
        except Exception:
            continue
        if raw[:4] == b'%PDF':
            f = O / f'{base}_{len(pdfs)}.pdf'; f.write_bytes(raw); pdfs.append(f)
    txt = re.sub(r'<[^>]+>', ' ', t)
    if KW.search(txt) and not base.startswith('Composicao'):
        trechos(base, txt, 15)
print('pdfs:', [str(x.name) for x in pdfs])
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None; print('pypdf ausente')
for f in pdfs:
    if PdfReader is None: break
    try:
        r = PdfReader(str(f)); txt = '\n'.join((pg.extract_text() or '') for pg in r.pages)
    except Exception as e:
        print('falha', f.name, e); continue
    (O / (f.stem + '.txt')).write_text(txt, encoding='utf-8'); print('==', f.name, len(r.pages), 'páginas'); trechos(f.name, txt, 60)
