"""E5as: confere as linhas propostas contra os arquivos do master e as asserções de tests/test_ff3_pacote.py (sha256 de 64, trecho, datas, chaves novas), sem nomes nem CPF.
Uso: e5as_conferir.py <saidas> <pasta master> <pasta PR 142 ou vazio> <arquivo de hashes de nomes, fora do repositório>"""
import sys, csv, re, io
from datetime import date
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
OUT, M = Path(sys.argv[1]), Path(sys.argv[2]); PR = Path(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] else None
NOMES_H = {l.strip() for l in open(sys.argv[4], encoding='utf-8') if l.strip()}   # sha256[:16] de palavras de nomes de pessoas físicas: arquivo fora do repositório
CPF = re.compile(r'\d{3}\.\d{3}\.\d{3}-\d{2}')
import hashlib
def tem_nome(s): return bool(CPF.search(s)) or any(hashlib.sha256(w.lower().encode()).hexdigest()[:16] in NOMES_H for w in re.findall(r'\w+', s))
CHAVE = {'conversoes_curadas.csv': ('company_id', 'classe_origem', 'data_vigencia'), 'descartes_curados_2_25.csv': ('caso',), 'leituras_curadas_2_25.csv': ('caso',), 'quantidades_curadas_2_25.csv': ('caso',)}
erros = 0
for f in sorted(OUT.glob('proposta_*.csv')):
    nome = f.name[len('proposta_'):]; b = f.read_bytes()
    linhas = list(csv.DictReader(io.StringIO(b.decode('utf-8'))))
    hm = next(csv.reader(io.StringIO((M / nome).read_text('utf-8').splitlines()[0])))
    ok = [b.count(b'\r') == 0, list(linhas[0].keys()) == hm, not tem_nome(b.decode('utf-8'))]
    exist = {tuple(r[k] for k in CHAVE[nome]) for r in csv.DictReader(io.StringIO((M / nome).read_text('utf-8')))}
    if PR and (PR / nome).exists():
        exist |= {tuple(r[k] for k in CHAVE[nome]) for r in csv.DictReader(io.StringIO((PR / nome).read_text('utf-8')))}
    for r in linhas:
        k = tuple(r[x] for x in CHAVE[nome]); ok.append(k not in exist)
        if nome == 'descartes_curados_2_25.csv':
            ok += [len(r['sha256']) == 64, bool(r['trecho_literal'] and r['motivo'] and r['evidencia_doc']), bool(date.fromisoformat(r['evidencia_disponivel_desde'])), r['campos'] in ('tesouraria', 'emitidas', 'emitidas;tesouraria')]
        if nome == 'leituras_curadas_2_25.csv':
            ok += [len(r['sha256']) == 64, bool(r['trecho_literal']), bool(date.fromisoformat(r['evidencia_disponivel_desde'])), r['quantidade_certa'] in r['trecho_literal'].replace('.', ''), r['quantidade_lida'] in r['trecho_literal']]
        if nome == 'quantidades_curadas_2_25.csv':
            ok += [len(r['sha256']) == 64, bool(r['trecho_literal']), f"{int(r['emitidas']):,}".replace(',', '.') in r['trecho_literal']]
        if nome == 'conversoes_curadas.csv':
            ok += [bool(re.search(r'sha256 [0-9a-f]{64}', r['fonte'])), 'Trecho:' in r['nota'], int(r['q_convertida']) > 0, bool(date.fromisoformat(r['comprovado_em']))]
    print(f'{nome}: {len(linhas)} linhas, conferências {sum(ok)}/{len(ok)}', 'OK' if all(ok) else 'FALHA')
    erros += not all(ok)
print('erros:', erros); sys.exit(1 if erros else 0)
