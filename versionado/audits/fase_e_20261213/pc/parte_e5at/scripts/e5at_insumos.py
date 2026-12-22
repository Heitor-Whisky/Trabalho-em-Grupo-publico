"""E5at, item 4: confere as linhas que o PR 144 (113f06c7) acrescenta aos insumos curados contra a base (a8d46f2c) e contra as propostas da E5as (30857185):
campo a campo, sha256 do arquivo citado recalculado e trecho achado no arquivo (zip dos dados abertos: linha com todos os campos citados; XML do FRE: texto;
PDF do IPE: texto do pdftotext, espaços normalizados). Também confere que nenhuma linha acrescentada tem nome de pessoa (hashes de palavras, arquivo fora do repositório) nem CPF.
Uso: e5at_insumos.py <insumos 113f06c7> <insumos a8d46f2c> <propostas: as da E5as (30857185) e a da ata 392202 (E5at)> <pasta cvm da 2.25> <trechos do FRE do RAD> <pasta com as pastas ipe_*> <hashes de nomes>"""
import sys, csv, io, re, hashlib, zipfile, subprocess, unicodedata
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
NOVO, BASE, PROP, CVM, TR, MOT, NH = map(Path, sys.argv[1:8])
NOMES_H = {l.strip() for l in open(NH, encoding='utf-8') if l.strip()}
CPF = re.compile(r'\d{3}\.\d{3}\.\d{3}-\d{2}')
tem_nome = lambda s: bool(CPF.search(s)) or any(hashlib.sha256(w.lower().encode()).hexdigest()[:16] in NOMES_H for w in re.findall(r'\w+', s))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
norm = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s).replace('“', '"').replace('”', '"').replace('’', "'")).strip()
ARQ = {'conversoes_curadas.csv': ('company_id', 'classe_origem', 'data_vigencia'), 'descartes_curados_2_25.csv': ('caso',), 'leituras_curadas_2_25.csv': ('caso',), 'quantidades_curadas_2_25.csv': ('caso',)}
ler = lambda p: list(csv.DictReader(io.StringIO(Path(p).read_text('utf-8')))) if Path(p).exists() else []
_pdf = {}
def pdf(prot):
    if prot not in _pdf:
        ps = sorted(MOT.glob(f'ipe_*/{prot}.pdf')); hs = {sha(p) for p in ps}
        txt = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-raw', str(ps[0]), '-'], capture_output=True).stdout.decode('utf-8') if ps else ''
        _pdf[prot] = (ps, hs, norm(txt))
    return _pdf[prot]
def zip_trecho(ev, h, tre):
    m = re.search(r'\((\w+)_cia_aberta_(\d{4})\.zip::([\w.]+)\)', ev); t, ano, mem = m.groups()
    z = next(x for x in (CVM / t / f'{t}_cia_aberta_{ano}.zip', CVM.parent / t / f'{t}_cia_aberta_{ano}.zip') if x.exists())   # o FRE fica fora de cvm/ no corte da 2.25
    ok_sha = sha(z) == h
    corpo = tre.split(': ', 1)[1] if tre.startswith(mem) else tre
    with zipfile.ZipFile(z) as zz:
        linhas = list(csv.DictReader(io.StringIO(zz.read(mem).decode('latin1')), delimiter=';'))
    achados = []
    for seg in corpo.split(' | '):
        kv = dict(x.split(' ', 1) for x in seg.split('; '))
        achados.append(any(all((r.get(k) or 'None') == v for k, v in kv.items()) for r in linhas))   # o trecho escreve o campo vazio como None
    return ok_sha, all(achados), f'{z.name}::{mem}, {sum(achados)}/{len(achados)} trechos'
erros = 0
for nome, chave in ARQ.items():
    novo, base, prop = ler(NOVO / nome), ler(BASE / nome), ler(PROP / f'proposta_{nome}')
    bset = {tuple(r.items()) for r in base}
    add = [r for r in novo if tuple(r.items()) not in bset]
    tirados = [r for r in base if tuple(r.items()) not in {tuple(x.items()) for x in novo}]
    pk = {tuple(r[k] for k in chave): r for r in prop}
    print(f'\n## {nome}: {len(add)} linhas acrescentadas, {len(tirados)} tiradas ou mudadas da base; {len(prop)} propostas na E5as')
    for r in add:
        k = tuple(r[x] for x in chave); p = pk.get(k)
        dif = [c for c in r if p is None or r[c] != p.get(c)]
        ok, info = [], ''
        if nome in ('descartes_curados_2_25.csv', 'leituras_curadas_2_25.csv'):
            if '.zip::' in r['evidencia_doc']:
                a, b, info = zip_trecho(r['evidencia_doc'], r['sha256'], r['trecho_literal']); ok += [a, b]
            else:
                doc = re.search(r'FRE (\d+)', r['evidencia_doc']).group(1); xn = re.search(r'\(([^)]+\.xml)\)', r['evidencia_doc']).group(1)
                x = TR / doc / xn; ok += [sha(x) == r['sha256'], all(norm(s) in norm(x.read_text('utf-8', errors='replace')) for s in r['trecho_literal'].split(' | '))]   # trechos separados por ' | '; info = f'{doc}/{xn}'
        elif nome == 'conversoes_curadas.csv':
            prot, h = re.search(r'protocolo (\d+), sha256 ([0-9a-f]{64})', r['fonte']).groups(); ps, hs, txt = pdf(prot)
            tre = r['nota'].split('Trecho:', 1)[1].split(' | ')
            ok += [hs == {h}, all(norm(t) in txt for t in tre)]; info = f'{prot}.pdf em {len(ps)} pasta(s), {sum(norm(t) in txt for t in tre)}/{len(tre)} trechos'
        elif nome == 'quantidades_curadas_2_25.csv':
            prot = re.search(r'numProtocolo=(\d+)', r['url']).group(1); ps, hs, txt = pdf(prot)
            ok += [hs == {r['sha256']}, all(norm(s) in txt for s in r['trecho_literal'].split(' | '))]; info = f'{prot}.pdf em {len(ps)} pasta(s)'
        ok.append(not tem_nome(','.join(r.values())))
        st = 'OK' if all(ok) and not dif else 'FALHA'
        erros += st != 'OK'
        print(f"  {'/'.join(k)}: igual à proposta: {'sim' if not dif else 'NÃO ' + str(dif)}; sha256 {'confere' if ok[0] else 'NÃO confere'}; trecho {'achado' if ok[1] else 'NÃO achado'}; sem nome {'sim' if ok[-1] else 'NÃO'}; {info} -> {st}")
    for r in tirados:
        print('  tirada ou mudada da base:', '/'.join(r[x] for x in chave)); erros += 1
    falta = [k for k in pk if k not in {tuple(r[x] for x in chave) for r in add}]
    if falta: print('  propostas da E5as que o PR não traz:', ['/'.join(k) for k in falta])
print('\nerros:', erros)
