"""Q1 0d: texto dos FRE no formato web (um XML grande, PDFs embutidos em base64). Dados não confiáveis: lidos em memória, nada executado.
Grava saida/textos/<id>.txt: texto das tags (com o caminho da tag-mãe) e o texto de cada PDF embutido."""
import base64, html, io, re, sys, zipfile, hashlib
from pathlib import Path
import pypdf
B, S = Path(sys.argv[1]), Path(sys.argv[2])
for idr in sys.argv[3:]:
    f = B / f'{idr}.zip'; z = zipfile.ZipFile(f)
    n = next(x for x in z.namelist() if 'FRE' in x and x.endswith('.xml'))
    t = z.read(n).decode('utf-8', 'replace')
    pdfs = []
    def troca(m):
        try:
            r = pypdf.PdfReader(io.BytesIO(base64.b64decode(m.group(1))))
            pdfs.append('\n'.join((p.extract_text() or '') for p in r.pages))
        except Exception as e:
            pdfs.append(f'[erro ao ler o PDF: {type(e).__name__}]')
        return f'<ImagemObjetoArquivoPdf>[[PDF {len(pdfs)}]]\n{pdfs[-1]}\n[[fim PDF {len(pdfs)}]]</ImagemObjetoArquivoPdf>'
    t = re.sub(r'<ImagemObjetoArquivoPdf>([^<]+)</ImagemObjetoArquivoPdf>', troca, t)
    t = html.unescape(t)
    t = re.sub(r'<([A-Za-z_][A-Za-z0-9_]*)>([^<]*)</\1>', lambda m: f'{m.group(1)}={m.group(2).strip()}' if m.group(2).strip() not in ('', 'false') else '', t)
    t = re.sub(r'<(/?)([A-Za-z_][A-Za-z0-9_]*)[^>]*>', lambda m: '' if m.group(1) else f'\n## {m.group(2)}', t)
    t = re.sub(r'[ \t\r\f\v]+', ' ', t); t = re.sub(r'\n\s*\n+', '\n', t)
    (S / f'{idr}.txt').write_text(f'### pacote {idr} sha256 {hashlib.sha256(f.read_bytes()).hexdigest()} membro {n}\n' + t, encoding='utf-8')
    print(idr, len(t), len(pdfs))
