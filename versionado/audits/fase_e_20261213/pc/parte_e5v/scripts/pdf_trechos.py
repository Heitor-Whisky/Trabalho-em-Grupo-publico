"""E5v: texto de PDFs (pypdf, e fitz para o truncado) e trechos com palavras-chave. Rodar com python -I. Uso: pdf_trechos.py <pasta_pdfs> <saida_txt>"""
import sys, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
D, O = Path(sys.argv[1]), Path(sys.argv[2])
KW = re.compile(r'(tesouraria|cancelamento|cancelad|grupamento|agrupamento|1\.300\.000|2\.804\.400|16\.108\.800|15\.508\.800|267\.161\.334|283\.270\.134|53\.432\.265)', re.I)
out = []
for f in sorted(D.glob('*.pdf')):
    txt = ''
    try:
        import fitz
        doc = fitz.open(str(f)); txt = '\n'.join(pg.get_text() for pg in doc); n = doc.page_count
    except Exception as e:
        try:
            from pypdf import PdfReader
            r = PdfReader(str(f), strict=False); txt = '\n'.join((pg.extract_text() or '') for pg in r.pages); n = len(r.pages)
        except Exception as e2:
            out.append(f'== {f.name}: falha {e} / {e2}'); continue
    (O.parent / (f.stem + '.txt')).write_text(txt, encoding='utf-8')
    out.append(f'== {f.name}: {n} páginas, {len(txt)} caracteres')
    t = re.sub(r'\s+', ' ', txt); ult = -1000
    for m in KW.finditer(t):
        if m.start() - ult < 400: continue
        ult = m.start(); out.append(f'  [{f.name}] ...{t[max(0, m.start()-300):m.end()+500]}...')
O.write_text('\n'.join(out), encoding='utf-8'); print('\n'.join(out[:3]), '\n', len(out), 'linhas')
