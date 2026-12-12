"""Q1 0b: inventário dos pacotes baixados (dados não confiáveis: só zipfile em memória, nada é extraído para o disco nem executado)."""
import csv, io, sys, zipfile
from pathlib import Path
B = Path(sys.argv[1])
def membros(zb, pref=''):
    z = zipfile.ZipFile(io.BytesIO(zb))
    for i in z.infolist():
        n = pref + i.filename
        yield n, i.file_size
        if i.filename.lower().endswith(('.fre', '.zip')) and i.file_size < 400e6:
            b = z.read(i)
            if b[:4] == b'PK\x03\x04':
                yield from membros(b, n + '!')
w = csv.writer(open(B.parent / 'saida' / 'q1_0b_inventario.csv', 'w', encoding='utf-8', newline='')); w.writerow(['id_rad', 'membro', 'bytes'])
for f in sorted(B.glob('*.zip'), key=lambda p: int(p.stem)):
    for n, s in membros(f.read_bytes()):
        w.writerow([f.stem, n, s])
