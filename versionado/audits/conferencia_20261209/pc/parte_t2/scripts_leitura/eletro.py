import sys, re
from pathlib import Path
for i in sys.argv[2].split(','):
    L = (Path(sys.argv[1]) / i / 'externo.u8').read_text('utf-8', 'replace').splitlines()
    print('=====', i, L[0][:70])
    for k, l in enumerate(L):
        if re.search(r'^\s*\d+\.\d+(\.\d+)?\s+Ações em tesouraria', l, re.I):
            bloco = [x for x in L[k:k + 45] if re.search(r'PN[AB]?|ON|Total|tesouraria', x)]
            print('\n'.join(x.rstrip()[:200] for x in bloco[:22])); break
