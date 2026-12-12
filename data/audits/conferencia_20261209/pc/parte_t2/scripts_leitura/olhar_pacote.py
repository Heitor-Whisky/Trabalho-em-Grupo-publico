import sys, zipfile, io, re
p = sys.argv[1]
z = zipfile.ZipFile(p)
for n in z.namelist(): print('ext', n, z.getinfo(n).file_size)
for n in z.namelist():
    if n.lower().endswith(('.itr','.dfp')):
        zi = zipfile.ZipFile(io.BytesIO(z.read(n)))
        for m in zi.namelist(): print('  int', m, zi.getinfo(m).file_size)
        x = zi.read('ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml').decode('utf-8','replace')
        for tag in ('QuantidadeAcaoOrdinariaCapitalIntegralizado','QuantidadeAcaoPreferencialCapitalIntegralizado','QuantidadeAcaoOrdinariaTesouraria','QuantidadeAcaoPreferencialTesouraria','CodigoEscalaQuantidade','DataReferencia'):
            print(tag, re.findall(f'<{tag}>([^<]*)', x)[:4])
        f = [m for m in zi.namelist() if 'FormularioDemonstracao' in m]
        for m in f:
            y = zi.read(m).decode('utf-8','replace'); print(m, re.findall('<CodigoEscala\w*>[^<]*', y))
