import zipfile, csv, io, sys
from pathlib import Path
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados'); FC = Path('C:/motor_execucoes/fre_capital_20261207')
for t in ('itr','dfp'):
    for y in range(2011,2015):
        z = zipfile.ZipFile(TP/f'{t}/{t}_cia_aberta_{y}.zip')
        for r in csv.DictReader(io.TextIOWrapper(z.open(f'{t}_cia_aberta_{y}.csv'), encoding='latin-1'), delimiter=';'):
            if r['CD_CVM'].lstrip('0') in ('21393','8753'): print(t,y,r['CD_CVM'],r['DT_REFER'],r['VERSAO'],r['ID_DOC'],r['DT_RECEB'])
for y in range(2010,2015):
    z = zipfile.ZipFile(FC/f'fre_cia_aberta_{y}.zip')
    for r in csv.DictReader(io.TextIOWrapper(z.open(f'fre_cia_aberta_{y}.csv'), encoding='latin-1'), delimiter=';'):
        if r['CD_CVM'].lstrip('0') in ('21393','8753'): print('fre',y,r['CD_CVM'],r['DT_REFER'],r['VERSAO'],r['ID_DOC'],r['DT_RECEB'])
