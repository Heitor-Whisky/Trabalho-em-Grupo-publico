"""E5ah: leitura dos arquivos originais (dados abertos da CVM já baixados): FRE (17.1, 17.2, 17.3), composição do capital de ITR/DFP, índice do IPE.
Só lê. Uso: python -I e5ah_brutos.py <fre_dir> <itr_dfp_safra> <ipe_dir> <cad_csv> <saida>"""
import sys, io, csv, zipfile, hashlib, glob, os, re
sys.stdout.reconfigure(encoding='utf-8')
FRE, SAF, IPE, CAD, OUT = sys.argv[1:6]
CIAS = {'021636': (2010, 2021), '020028': (2010, 2011), '016101': (2024, 2025), '007870': (2010, 2011), '008672': (2021, 2022), '013765': (2010, 2011), '022365': (2010, 2014)}
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()
cnpj = {}
with open(CAD, encoding='latin-1') as f:
    for r in csv.DictReader(f, delimiter=';'):
        cd = r.get('CD_CVM', '').zfill(6)
        if cd in CIAS:
            cnpj[r['CNPJ_CIA']] = cd
print('CNPJ:', cnpj)
def ler(z, nome):
    with zipfile.ZipFile(z) as f:
        if nome not in f.namelist():
            return []
        return list(csv.DictReader(io.TextIOWrapper(f.open(nome), encoding='latin-1'), delimiter=';'))
shas = {}
def anos(cd):
    a, b = CIAS[cd]; return range(a, b + 1)
# FRE
fre = []
for ano in range(2010, 2026):
    z = f'{FRE}/fre_cia_aberta_{ano}.zip'
    if not os.path.exists(z):
        continue
    quer = {c for c in CIAS if ano in anos(c) or ano - 1 in anos(c)}
    if not quer:
        continue
    shas[os.path.basename(z)] = sha(z)
    for tab in ('capital_social', 'capital_social_aumento', 'capital_social_desdobramento', 'capital_social_reducao', 'capital_social_classe_acao', 'capital_social_aumento_classe_acao', 'capital_social_desdobramento_classe_acao'):
        nome = f'fre_cia_aberta_{tab}_{ano}.csv'
        for r in ler(z, nome):
            cd = cnpj.get(r['CNPJ_Companhia'])
            if cd in quer:
                fre.append({'zip': os.path.basename(z), 'arquivo': nome, 'cd': cd, **r})
with open(OUT + '/fre_linhas.csv', 'w', newline='', encoding='utf-8') as f:
    cols = sorted({k for r in fre for k in r}, key=lambda k: (k not in ('zip', 'arquivo', 'cd', 'ID_Documento', 'Versao', 'Data_Referencia'), k))
    w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(fre)
print('FRE linhas:', len(fre))
# ITR/DFP composição (dados abertos, desde 2020)
comp = []
for tipo in ('itr', 'dfp'):
    for z in sorted(glob.glob(f'{SAF}/{tipo}/{tipo}_cia_aberta_20*.zip')):
        ano = int(re.search(r'(\d{4})\.zip$', z).group(1))
        quer = {c for c in CIAS if ano in anos(c) or ano - 1 in anos(c)}
        if not quer:
            continue
        nome = f'{tipo}_cia_aberta_composicao_capital_{ano}.csv'
        rows = [r for r in ler(z, nome) if cnpj.get(r['CNPJ_CIA']) in quer]
        if rows:
            shas[os.path.basename(z)] = sha(z)
        for r in rows:
            comp.append({'zip': os.path.basename(z), 'arquivo': nome, 'cd': cnpj[r['CNPJ_CIA']], **r})
with open(OUT + '/composicao_linhas.csv', 'w', newline='', encoding='utf-8') as f:
    cols = sorted({k for r in comp for k in r}, key=lambda k: (k not in ('zip', 'arquivo', 'cd', 'ID_DOC', 'VERSAO', 'DT_REFER'), k))
    w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(comp)
print('composição linhas:', len(comp))
# IPE
pal = re.compile(r'capital|aument|desdobr|grupam|convers|bonific|homolog|subscri|emiss|ações|acoes', re.I)
ipe = []
for z in sorted(glob.glob(f'{IPE}/ipe_cia_aberta_*.zip')):
    ano = int(re.search(r'(\d{4})\.zip$', z).group(1))
    quer = {c for c in CIAS if ano in anos(c) or ano - 1 in anos(c)}
    if not quer:
        continue
    shas[os.path.basename(z)] = sha(z)
    for r in ler(z, f'ipe_cia_aberta_{ano}.csv'):
        cd = r['Codigo_CVM'].zfill(6)
        if cd in quer:
            txt = ' | '.join(r.get(k) or '' for k in ('Categoria', 'Tipo', 'Especie', 'Assunto'))
            ipe.append({'zip': os.path.basename(z), 'cd': cd, 'relevante': bool(pal.search(txt)), **r})
with open(OUT + '/ipe_linhas.csv', 'w', newline='', encoding='utf-8') as f:
    cols = list(ipe[0].keys()); w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(ipe)
print('IPE linhas:', len(ipe), '| relevantes:', sum(r['relevante'] for r in ipe))
with open(OUT + '/sha256_zips.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['zip', 'sha256']); w.writerows(sorted(shas.items()))
print('zips:', len(shas))
