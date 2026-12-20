import zipfile, io, sys, re
z = zipfile.ZipFile(sys.argv[1])
inner = [n for n in z.namelist()][0]
zi = zipfile.ZipFile(io.BytesIO(z.read(inner)))
print(zi.namelist())
t = zi.read('ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml').decode('utf-8', 'ignore')
for m in re.finditer(r'<(QuantidadeAcao\w*|CodigoEscalaQuantidade|DataReferenciaDocumento|DataFimPeriodo\w*)>([^<]*)<', t):
    print(m.group(1), m.group(2))
