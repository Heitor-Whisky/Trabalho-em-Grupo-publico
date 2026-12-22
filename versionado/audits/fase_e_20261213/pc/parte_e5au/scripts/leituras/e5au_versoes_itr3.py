"""016705: PL e tesouraria por versão (DadosDocumento.xlsx sem modo read_only, que trunca as abas)."""
import sys, zipfile, io
from pathlib import Path
import openpyxl
sys.stdout.reconfigure(encoding='utf-8')
TR, V1 = Path(sys.argv[1]), Path(sys.argv[2])
def dump(b, rot):
    wb = openpyxl.load_workbook(io.BytesIO(b), data_only=True)
    print(f'\n== {rot}')
    for t in ('Composicao Capital', 'DF Ind Passivo', 'DF Ind DMPL Atual'):
        ws = wb[t]
        for row in ws.iter_rows(values_only=True):
            cel = ['' if x is None else str(x) for x in row]
            k = cel[0].strip() if cel else ''
            if t == 'Composicao Capital' and k[:1].isdigit() or (t == 'DF Ind Passivo' and (k in ('2', '2.03', '2.03.01', '2.03.02', '2.03.02.05', '2.03.02.06', '2.03.04.09', '2.03.05'))) \
               or (t == 'DF Ind DMPL Atual' and k[:1] == '5' and k.count('.') <= 2 and any(c not in ('0', '') for c in cel[2:8])):
                print(f'   [{t}]', ' | '.join(cel[:9]))
for d in ('130585', '130588', '133129', '133130', '133131'):
    f = TR / d / 'DadosDocumento.xlsx'
    if f.exists(): dump(f.read_bytes(), f'trechos/{d}/DadosDocumento.xlsx')
for d in ('133131', '135601'):
    with zipfile.ZipFile(V1 / f'{d}.zip') as zz: dump(zz.read('DadosDocumento.xlsx'), f'{d}.zip::DadosDocumento.xlsx')
