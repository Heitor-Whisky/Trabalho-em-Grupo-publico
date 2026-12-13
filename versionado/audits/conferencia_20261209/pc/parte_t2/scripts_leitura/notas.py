"""Extrai do pacote RAD (dado não confiável; rodar com python -I) os trechos das notas (AnexoTexto.xml) que falam de ações em tesouraria."""
import sys, zipfile, io, re, html
p, ctx = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 400
z = zipfile.ZipFile(p)
inner = [n for n in z.namelist() if n.lower().endswith(('.itr', '.dfp'))][0]
zi = zipfile.ZipFile(io.BytesIO(z.read(inner)))
x = zi.read('AnexoTexto.xml').decode('utf-8', 'replace')
t = html.unescape(html.unescape(x))
t = re.sub(r'<[^>]+>', ' ', t); t = re.sub(r'\s+', ' ', t)
for m in re.finditer(r'tesouraria', t, re.I):
    print('...', t[max(0, m.start() - ctx): m.end() + ctx], '...\n')
