"""Procura padrões (regex) nos textos dos pacotes listados; imprime id, data do cabeçalho e o primeiro acerto de cada padrão. python -I."""
import sys, re
from pathlib import Path
O = Path(sys.argv[1]); ids = sys.argv[2].split(','); pads = sys.argv[3:]
for i in ids:
    f = O / i / 'externo.u8'
    if not f.exists():
        print(i, 'sem texto'); continue
    t = f.read_text('utf-8', 'replace'); h = re.search(r'\d\d/\d\d/\d{4}', t.splitlines()[0])
    res = []
    for p in pads:
        m = re.search(p, t, re.I | re.S)
        res.append(re.sub(r'\s+', ' ', m.group(0))[:160] if m else '-')
    print(i, h.group(0) if h else '', ' | '.join(res))
