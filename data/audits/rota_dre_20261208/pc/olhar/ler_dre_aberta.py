"""Lê, dos ZIPs dos dados abertos da CVM (ITR e DFP) da safra local, a DRE consolidada de uma companhia: todas as linhas das contas pedidas, todas as versões.
Uso: python -I ler_dre_aberta.py <pasta_safra> <cd_cvm> <ano,...> <conta,...>"""
import csv, io, sys, zipfile
from pathlib import Path
pasta, cd, anos, contas = Path(sys.argv[1]), sys.argv[2].lstrip('0'), sys.argv[3].split(','), sys.argv[4].split(',')
for tipo in ('itr', 'dfp'):
    for ano in anos:
        z = pasta / tipo / f'{tipo}_cia_aberta_{ano}.zip'
        if not z.exists():
            continue
        with zipfile.ZipFile(z) as zf:
            nome = f'{tipo}_cia_aberta_DRE_con_{ano}.csv'
            if nome not in zf.namelist():
                continue
            with zf.open(nome) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1'), delimiter=';'):
                    if r['CD_CVM'].lstrip('0') == cd and r['CD_CONTA'] in contas:
                        print(tipo.upper(), r['DT_REFER'], 'v' + r['VERSAO'], r['ORDEM_EXERC'][:4], r['DT_INI_EXERC'], r['DT_FIM_EXERC'], r['CD_CONTA'], r['DS_CONTA'][:40], r['ESCALA_MOEDA'], r['VL_CONTA'], sep=' | ')
