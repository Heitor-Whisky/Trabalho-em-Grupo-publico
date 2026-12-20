"""E5q: lista, só por nome, os pacotes e pastas com número de documento no projeto e em C:/motor_execucoes. Não abre nem baixa arquivo e não segue junctions.
Uso: e5q_nomes_no_disco.py <saida.txt>"""
import os, re, sys
n = 0
with open(sys.argv[1], 'w', encoding='utf-8') as out:
    for raiz in ('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA', 'C:/motor_execucoes'):
        pilha = [raiz]
        while pilha:
            d = pilha.pop()
            try: it = list(os.scandir(d))
            except OSError as e: print('erro', d, e); continue
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    if e.is_junction() or e.name in ('.git', 'node_modules', '__pycache__'): continue
                    pilha.append(e.path)
                    if re.fullmatch(r'\d{4,6}', e.name): out.write(e.path.replace('\\', '/') + '/\n'); n += 1
                elif re.search(r'(^|[_\-])\d{4,6}([_\-][^/]*)?\.zip$', e.name) or re.search(r'DFP.*\.zip$', e.name, re.I): out.write(e.path.replace('\\', '/') + '\n'); n += 1
print(n)
