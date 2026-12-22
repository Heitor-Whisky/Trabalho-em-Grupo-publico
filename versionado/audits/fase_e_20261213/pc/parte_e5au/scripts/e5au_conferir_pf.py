"""Conferência de pessoas físicas na pasta publicada: monta, por script, a lista de nomes (nos textos das atas e avisos: o trecho antes de cada CPF; no item 15.1 dos FRE das 7 companhias: acionistas e acionistas relacionados com tipo PF) e procura cada nome e qualquer CPF nos arquivos da pasta. A lista fica fora do repositório; o log só traz contagens."""
import sys, re, io, zipfile, csv, unicodedata
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
TX, FRE, PUB, LISTA = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
norm = lambda s: re.sub(r'\s+', ' ', ''.join(ch for ch in unicodedata.normalize('NFKD', s.upper()) if ord(ch) < 128)).strip()
CPF = re.compile(r'\d{3}\.\d{3}\.\d{3}-\d{2}')
nomes = set()
for f in TX.glob('*.txt'):
    t = re.sub(r'\s+', ' ', f.read_text(encoding='utf-8'))
    for m in CPF.finditer(t):
        antes = t[max(0, m.start() - 220):m.start()]
        for cand in re.findall(r'([A-ZÀ-Ý][A-Za-zÀ-ÿ\.\'’]+(?: (?:d[aeo]s?|e|[A-ZÀ-Ý][A-Za-zÀ-ÿ\.\'’]+)){1,6})\s*,', antes):
            if len(cand.split()) >= 2: nomes.add(norm(cand))
CNPJ = {'02.217.319/0001-07', '92.012.467/0001-70', '82.643.537/0001-34', '08.613.550/0001-98', '61.189.288/0001-89', '08.797.760/0001-83', '14.110.585/0001-07', '08.534.605/0001-74'}
n_fre = 0
for z in sorted(FRE.glob('fre_cia_aberta_20*.zip')):
    a = z.stem[-4:]
    with zipfile.ZipFile(z) as zz:
        nm = f'fre_cia_aberta_posicao_acionaria_{a}.csv'
        if nm not in zz.namelist(): continue
        d = pl.read_csv(io.BytesIO(zz.read(nm)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
    d = d.filter(pl.col('CNPJ_Companhia').is_in(list(CNPJ)))
    tp = [x for x in d.columns if 'Tipo_Pessoa' in x]
    for r in d.iter_rows(named=True):
        for col_n, col_t in (('Acionista', 'Tipo_Pessoa_Acionista'), ('Acionista_Relacionado', 'Tipo_Pessoa_Acionista_Relacionado')):
            if r.get(col_t) == 'PF' and r.get(col_n): nomes.add(norm(r[col_n])); n_fre += 1
GENERICOS = ('TESOURARIA', 'OUTROS', 'ACOES ')  # linhas genéricas do 15.1 que algumas companhias marcam como PF
nomes = {n for n in nomes if len(n) >= 8 and not any(g in n for g in GENERICOS)}
LISTA.write_text('\n'.join(sorted(nomes)), encoding='utf-8')
print('nomes montados:', len(nomes), '| linhas PF lidas nos FRE:', n_fre)
achados = 0
for f in sorted(p for p in PUB.rglob('*') if p.is_file()):
    t = norm(f.read_text(encoding='utf-8', errors='replace'))
    k = sum(1 for n in nomes if n in t); cpfs = len([m for m in CPF.findall(f.read_text(encoding='utf-8', errors='replace')) if m != '000.000.000-00'])
    achados += k + cpfs
    if k or cpfs: print('ACHADO', f.relative_to(PUB), '| nomes', k, '| CPF', cpfs)
print('arquivos conferidos:', sum(1 for p in PUB.rglob('*') if p.is_file()), '| achados:', achados)
