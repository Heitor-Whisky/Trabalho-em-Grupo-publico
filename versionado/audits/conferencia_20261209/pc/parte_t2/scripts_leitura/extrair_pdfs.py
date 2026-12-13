"""Tira de cada pacote RAD (dado não confiável; python -I) os PDFs: o externo e os anexos (notas) em base64 do AnexoDocumento.xml,
e o XML de composição e o formulário (escala), para rad_txt/<id>/. Não executa nada do pacote."""
import sys, zipfile, io, re, base64
from pathlib import Path
R, O = Path(sys.argv[1]), Path(sys.argv[2])
for p in sorted(R.glob('*.zip'), key=lambda q: int(q.stem)):
    d = O / p.stem
    if (d / 'feito').exists():
        continue
    d.mkdir(parents=True, exist_ok=True)
    try:
        z = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        print('ruim', p.name); continue
    for n in z.namelist():
        if n.lower().endswith('.pdf'):
            (d / 'externo.pdf').write_bytes(z.read(n))
        elif n.lower().endswith('.xml'):
            (d / ('ext_' + Path(n).name)).write_bytes(z.read(n))
        elif n.lower().endswith(('.itr', '.dfp', '.fre')):
            zi = zipfile.ZipFile(io.BytesIO(z.read(n)))
            for m in zi.namelist():
                if m == 'AnexoDocumento.xml':
                    x = zi.read(m).decode('utf-8', 'replace')
                    for k, b in enumerate(re.findall(r'<ImagemObjetoArquivoPdf>([^<]*)</ImagemObjetoArquivoPdf>', x)):
                        (d / f'anexo_{k:02d}.pdf').write_bytes(base64.b64decode(b))
                elif m.startswith(('ComposicaoCapital', 'FormularioDemonstracao', 'PeriodoDemonstracao')) or 'Tesouraria' in m or m.startswith(('Capital', 'Formulario')):
                    (d / Path(m).name).write_bytes(zi.read(m))
    (d / 'feito').write_text('ok')
    print(p.stem, len(list(d.glob('*.pdf'))))
