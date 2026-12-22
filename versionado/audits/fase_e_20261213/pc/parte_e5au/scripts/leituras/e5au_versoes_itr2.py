"""016705: por versão disponível no PC, linhas 2.03* do BP passivo (ind/cons), composição do capital e linhas da DMPL com valor na coluna de reservas/tesouraria ou capital (DadosDocumento.xlsx)."""
import sys, zipfile, io
from pathlib import Path
import openpyxl
sys.stdout.reconfigure(encoding='utf-8')
TR, V1 = Path(sys.argv[1]), Path(sys.argv[2])
def dump(b, rot):
    wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
    print(f'\n== {rot}: abas {[ws.title for ws in wb.worksheets]}')
    for ws in wb.worksheets:
        t = ws.title
        if not (t.startswith('DF Ind') or t.startswith('DF Cons') or t == 'Composicao Capital'): continue
        if 'Ativo' in t or 'DRE' in t or 'DFC' in t or 'DVA' in t or 'Resultado' in t or 'Penultimo' in t: continue
        for row in ws.iter_rows(values_only=True):
            cel = [str(x) if x is not None else '' for x in row]
            if not any(cel): continue
            k = cel[0].strip()
            if t == 'Composicao Capital' or ('Passivo' in t and k.startswith('2.03') and k.count('.') <= 2) or ('Passivo' in t and k in ('2.03.02.05', '2.03.04.09', '2.03.02.06')) \
               or ('DMPL' in t and 'Atual' in t and k[:4] in ('5.01', '5.04', '5.07') and k.count('.') <= 2):
                print(f'   [{t}]', ' | '.join(cel)[:240])
for d in ('130585', '130588', '133129', '133130', '133131'):
    f = TR / d / 'DadosDocumento.xlsx'
    if f.exists(): dump(f.read_bytes(), f'trechos/{d}/DadosDocumento.xlsx')
for d in ('133131', '135601'):
    z = V1 / f'{d}.zip'
    with zipfile.ZipFile(z) as zz: dump(zz.read('DadosDocumento.xlsx'), f'{z.name}::DadosDocumento.xlsx')
