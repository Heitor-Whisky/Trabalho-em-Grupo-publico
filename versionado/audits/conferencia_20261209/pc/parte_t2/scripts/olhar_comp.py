import zipfile, csv, io, sys
from pathlib import Path
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
cv = sys.argv[1]
for y in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
    for t in ('itr', 'dfp'):
        zp = TP / f'{t}/{t}_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'{t}/{t}_cia_aberta_{y}.zip'
        z = zipfile.ZipFile(zp)
        idx = {}
        for r in csv.DictReader(io.TextIOWrapper(z.open(f'{t}_cia_aberta_{y}.csv'), encoding='latin-1'), delimiter=';'):
            if r['CD_CVM'].lstrip('0') == cv: idx[(r['DT_REFER'], r['VERSAO'])] = r
        cnpjs = {r['CNPJ_CIA'] for r in idx.values()}
        n = [m for m in z.namelist() if "composicao_capital" in m]
        if not n: print("sem composicao", t, y); continue
        for r in csv.DictReader(io.TextIOWrapper(z.open(n[0]), encoding='latin-1'), delimiter=';'):
            if r['CNPJ_CIA'] in cnpjs:
                i = idx.get((r['DT_REFER'], r['VERSAO']), {})
                print(t, r['DT_REFER'], r['VERSAO'], i.get('ID_DOC'), i.get('DT_RECEB'), 'ON', r['QT_ACAO_ORDIN_CAP_INTEGR'], 'tesON', r['QT_ACAO_ORDIN_TESOURO'], 'PN', r['QT_ACAO_PREF_CAP_INTEGR'], 'tesPN', r['QT_ACAO_PREF_TESOURO'])
