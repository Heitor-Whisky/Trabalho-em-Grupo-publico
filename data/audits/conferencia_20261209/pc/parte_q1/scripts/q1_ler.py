"""Lê um membro (texto) de um pacote baixado, em memória (dados não confiáveis). Uso: python -I q1_ler.py <zip> <membro com ! para aninhado> [max_chars] [regex]"""
import html, io, re, sys, zipfile
z, caminho = sys.argv[1], sys.argv[2]; mx = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
b = open(z, 'rb').read()
for p in caminho.split('!'):
    b = zipfile.ZipFile(io.BytesIO(b)).read(p)
t = b.decode('utf-8', 'replace')
t = html.unescape(html.unescape(t))
t = re.sub(r'<[^>]{0,200}>', ' ', t); t = re.sub(r'[ \t\r\f\v]+', ' ', t); t = re.sub(r'\n\s*\n+', '\n', t)
if len(sys.argv) > 4:
    for m in re.finditer(sys.argv[4], t, re.I | re.S):
        print('…', t[max(0, m.start() - 600): m.end() + 900].replace('\n', ' '), '…\n')
else:
    print(t[:mx])
