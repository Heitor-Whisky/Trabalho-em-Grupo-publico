"""Copia logs para publicação sem dados de pessoas físicas: em linhas de tabela com a célula 'PF', a célula anterior (nome) e a seguinte (CPF) viram '[pessoa física omitida]'; qualquer CPF (000.000.000-00) vira '[CPF omitido]'; nomes listados em argv[3] (um por linha, fora do repositório) viram '[nome omitido]'. Ao fim, confere que nada sobrou."""
import sys, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
SRC, DST, NOMES = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
nomes = [n.strip() for n in NOMES.read_text(encoding='utf-8').splitlines() if n.strip()]
CPF = re.compile(r'\b\d{3}\.\d{3}\.\d{3}-\d{2}\b')
tot = 0
for f in sorted(SRC.glob('*.txt')):
    out = []
    for l in f.read_text(encoding='utf-8').split('\n'):
        if '┆' in l:
            cel = l.split('┆')
            for i, x in enumerate(cel):
                if x.strip() == 'PF':
                    for k in (i - 1, i + 1):
                        if 0 <= k < len(cel): cel[k] = ' [pessoa física omitida] '; tot += 1
            l = '┆'.join(cel)
        l2 = CPF.sub('[CPF omitido]', l)
        for n in nomes: l2 = re.sub(re.escape(n), '[nome omitido]', l2, flags=re.I)
        tot += l2 != l; out.append(l2)
    (DST / f.name).write_text('\n'.join(out), encoding='utf-8', newline='\n')
resto = [(g.name, i) for g in DST.glob('*.txt') for i, l in enumerate(g.read_text(encoding='utf-8').split('\n')) if CPF.search(l) or any(n.lower() in l.lower() for n in nomes)]
print('substituições:', tot, '| sobras:', resto)
