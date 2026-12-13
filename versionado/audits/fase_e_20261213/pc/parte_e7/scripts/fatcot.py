import zipfile, io, sys, collections
alvo = set(sys.argv[2].split(','))
out = collections.defaultdict(set)
for zp in sys.argv[1].split(','):
    z = zipfile.ZipFile(zp)
    with z.open(z.namelist()[0]) as f:
        for l in io.TextIOWrapper(f, encoding='latin1'):
            if l[:2] != '01' or l[24:27] != '010': continue
            cod = l[12:24].strip()
            if cod in alvo:
                out[cod].add((l[2:8], l[210:217].strip(), l[39:49].strip()))
for k, v in sorted(out.items()):
    meses = sorted(v)
    print(k, 'fatcot', sorted({x[1] for x in v}), 'especi', sorted({x[2] for x in v}), meses[0][0], meses[-1][0])
