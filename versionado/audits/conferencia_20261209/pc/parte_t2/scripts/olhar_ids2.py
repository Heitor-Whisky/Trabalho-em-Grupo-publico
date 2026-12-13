import zipfile, csv, io, sys
from pathlib import Path
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados'); FC = Path('C:/motor_execucoes/fre_capital_20261207')
alvo = set(sys.argv[1].split(','))
anos = range(int(sys.argv[2]), int(sys.argv[3]) + 1)
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
for t in ('itr', 'dfp', 'fre'):
    for y in anos:
        zp = FC / f'fre_cia_aberta_{y}.zip' if t == 'fre' else (TP / f'{t}/{t}_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'{t}/{t}_cia_aberta_{y}.zip')
        z = zipfile.ZipFile(zp)
        for r in csv.DictReader(io.TextIOWrapper(z.open(f'{t}_cia_aberta_{y}.csv'), encoding='latin-1'), delimiter=';'):
            if r['CD_CVM'].lstrip('0') in alvo: print(t, y, r['CD_CVM'], r['DT_REFER'], r['VERSAO'], r['ID_DOC'], r['DT_RECEB'])
