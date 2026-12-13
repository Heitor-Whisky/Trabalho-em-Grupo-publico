"""Para cada pacote lido, grava saida/leitura/<id>.txt: cabeçalho, quadro Composição do Capital e os trechos das notas que falam de ações em
tesouraria com número (±3 linhas). Texto vindo de PDF do RAD (dado não confiável); python -I."""
import sys, re
from pathlib import Path
O, S = Path(sys.argv[1]), Path(sys.argv[2])
for d in sorted([p for p in O.iterdir() if p.is_dir()], key=lambda p: int(p.name)):
    f = d / 'externo.u8'
    if not f.exists():
        continue
    L = f.read_text('utf-8', 'replace').splitlines()
    out = [L[0] if L else '']
    for i, l in enumerate(L):
        if 'Composição do Capital' in l and i > 30:
            out += ['--- composição'] + L[i:i + 20]; break
    usados = set()
    for i, l in enumerate(L):
        if re.search(r'tesouraria', l, re.I) and not re.search(r'^\s*5\.0\d|Saldos Iniciais|Reservas de Capital|Resgate de', l):
            janela = range(max(0, i - 3), min(len(L), i + 4))
            if any(re.search(r'\d{1,3}(\.\d{3})+|\d{4,}', L[j]) for j in janela) and not usados.intersection(janela):
                out += [f'--- linha {i + 1}'] + [L[j] for j in janela]; usados.update(janela)
    (S / f'{d.name}.txt').write_text('\n'.join(out), 'utf-8')
