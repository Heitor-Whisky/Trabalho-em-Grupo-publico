"""Texto dos documentos do IPE que não são PDF (.doc antigo, OLE): as sequências legíveis em latin-1, sem o byte de preenchimento ÿ.
Roda com python -I. Uso: q2_texto_outros.py <pasta_baixados> <pasta_textos>."""
import csv, re, sys
from pathlib import Path
D, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
for r in csv.DictReader(open(D / 'indice.csv', encoding='utf-8')):
    if r['tipo'] == 'pdf' or (O / f"{r['protocolo']}.txt").exists(): continue
    b = (D / r['arquivo']).read_bytes()
    t = ' '.join(re.findall(r'[\x20-\x7e\xc0-\xfe]{6,}', b.decode('latin-1')))
    (O / f"{r['protocolo']}.txt").write_text(t, 'utf-8'); print(r['protocolo'], b[:4].hex(), len(t))
