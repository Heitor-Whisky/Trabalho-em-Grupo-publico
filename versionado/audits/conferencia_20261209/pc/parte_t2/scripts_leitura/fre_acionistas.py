"""Item 15.1 (posição acionária) do FRE do RAD: acionistas de nível 0 com quantidades ON/PN. python -I; dado não confiável."""
import zipfile, io, re, sys
z = zipfile.ZipFile(sys.argv[1])
n = [n for n in z.namelist() if n.endswith('.fre')][0]
zi = zipfile.ZipFile(io.BytesIO(z.read(n)))
x = zi.read('ControleAcionario.xml').decode('utf-8', 'replace')
for b in re.findall(r'<ControleAcionarioAcionista>(.*?)</ControleAcionarioAcionista>', x, re.S):
    g = lambda t: (re.findall(f'<{t}>([^<]*)</{t}>', b) or [''])[0]
    if g('Nivel') in ('0', ''):
        print(g('NomePessoa')[:40], '| ON', g('QuantidadeAcoesOrdinarias'), g('PercentualAcoesOrdinarias'), '| PN', g('QuantidadeAcoesPreferenciais'), g('PercentualAcoesPreferenciais'))
