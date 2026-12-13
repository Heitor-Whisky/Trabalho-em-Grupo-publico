"""Lista, em ordem de pagina, as linhas de um PDF que o leitor precisa olhar. NAO escolhe valor.

Uso: python -I -X utf8 localizar.py arquivo.pdf --saida pasta [--pdftotext caminho]
Cego por construcao: recebe so o PDF. Nao abre amostra.csv, coleta, painel nem parquet. O PDF e dado: so vira texto.
O texto vem do pdftotext do Poppler (-tsv, com a coordenada de cada palavra). As linhas sao remontadas pela altura na
pagina, porque o -layout do pdftotext 4.00 (o primeiro do PATH) trocou numeros de linha no teste de 29/11/2026.
"""
import argparse, csv, hashlib, importlib.util, json, os, re, statistics, subprocess, sys, unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location('rotulos', Path(__file__).resolve().with_name('rotulos.py'))  # -I nao acha vizinhos
rotulos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rotulos)
normal, AJUSTE = rotulos.normal, rotulos.AJUSTE

NUMERO = re.compile(r'[-−–]?\s*\(?\s*[-−–]?\s*\d[\d.,]*\s*\)?\s*%?')
PADROES = {
    'ebitda': rotulos.EBITDA.pattern,
    'sigla_parecida': rotulos.SIGLA_PARECIDA.pattern,
    'lucro_liquido': r'\b(lucro|prejuizo|resultado)\b(?:(?!financeir).){0,25}\bliquido\b|\b(lucro|prejuizo|resultado)\b.{0,15}\bd[oe] (periodo|exercicio)\b',
    'tributos': r'imposto de renda|contribuicao social|\bir(pj)?\s*(/|e|\+|&)\s*cs(ll)?\b|(tributos|impostos?) sobre o? ?(lucro|resultado)',
    'resultado_financeiro': r'(resultado|receitas?|despesas?).{0,15}financeir',
    'dda': r'depreciac|amortizac|exaustao|\bdeprec\.|\bd&a\b',
    'unidade': r'r\$\s*(mil|milhoes|milhares|mm|mi|bilhoes|bi)\b|\bem (milhares|milhoes|bilhoes|reais)\b'
               r"|r\$\s*(?:milhao|bilhao|thousands?|millions?|billions?|m)\b|\b(?:in|reais|brl) (?:mil|thousands?|millions?|billions?)\b"
               r"|r\$ ?['’‘]?000\b(?![.,]?\d)|\bx ?(?:r\$ ?)?1(?:[.,]?000){1,2}\b(?![.,]?\d)",
    'escopo': r'\bconsolidad|\bindividua(l|is)\b|\bcontroladora\b',
}
PADROES = {k: re.compile(v) for k, v in PADROES.items()}
TRIMESTRE = re.compile(r'\b[1-4]\s?[tq]\s?\d{2,4}\b|\btrimestr')
ANO = re.compile(r'\b20\d\d\b|\b12\s?m\d{0,4}\b|\b12 meses\b|\bdoze meses\b|\budm\b|\bltm\b|\bacumulad|\bexercicio')
DECLARA = re.compile(r'\b(i?cvm|instrucao|resolucao)\b')
MARGEM = re.compile(r'\bmargem\b|\bmg\.')
CONCILIACAO = ('lucro_liquido', 'tributos', 'resultado_financeiro', 'dda')


def achar_pdftotext(pedido=None):
    nome = 'pdftotext.exe' if os.name == 'nt' else 'pdftotext'
    pastas = [Path(p) / nome for p in os.environ.get('PATH', '').split(os.pathsep) if p]
    for c in ([Path(pedido)] if pedido else pastas):
        if not c.is_file():
            continue
        v = subprocess.run([str(c), '-v'], capture_output=True, timeout=20)
        texto = (v.stderr + v.stdout).decode('utf-8', 'replace')
        ajuda = subprocess.run([str(c), '-h'], capture_output=True, timeout=20)
        if 'poppler' in texto.lower() and b'-tsv' in ajuda.stderr + ajuda.stdout:
            return c, texto.splitlines()[0].strip()
    raise SystemExit('ERRO: nenhum pdftotext do Poppler com -tsv. Informe --pdftotext. Nada foi extraido.')


def paginas_do_pdf(pdf, exe):
    """{pagina: [(x, y_centro, altura, largura, palavra)]} e os avisos do Poppler."""
    r = subprocess.run([str(exe), '-enc', 'UTF-8', '-tsv', str(pdf), '-'], capture_output=True, timeout=100)
    avisos = r.stderr.decode('utf-8', 'replace').strip()
    if r.returncode:
        raise SystemExit(f'ERRO: pdftotext terminou com {r.returncode}: {avisos[:300]}')
    pag = {}
    for linha in r.stdout.decode('utf-8', 'replace').split('\n')[1:]:
        c = linha.rstrip('\r').split('\t', 11)
        if len(c) < 12:
            continue
        n = int(c[1])
        pag.setdefault(n, [])
        if c[0] == '5' and c[11].strip():
            x, y, larg, alt = (float(v) for v in c[6:10])
            pag[n].append((x, y + alt / 2, alt, larg, c[11]))
    # o numero de paginas vem do pdfinfo da mesma pasta: pagina vazia nao pode sumir da lista
    info = exe.with_name('pdfinfo' + exe.suffix)
    total = None
    if info.is_file():
        q = subprocess.run([str(info), str(pdf)], capture_output=True, timeout=30)
        m = re.search(rb'^Pages:\s+(\d+)', q.stdout, re.M)
        total = int(m.group(1)) if m else None
    for n in range(1, (total or max(pag, default=0)) + 1):
        pag.setdefault(n, [])
    return dict(sorted(pag.items())), avisos, total


def linhas_da_pagina(palavras):
    """Junta palavras na mesma altura; ' | ' marca um vao largo, isto e, uma provavel mudanca de coluna."""
    if not palavras:
        return []
    tol = 0.4 * statistics.median(p[2] for p in palavras)
    grupos = []
    for p in sorted(palavras, key=lambda p: p[1]):
        if grupos and abs(p[1] - grupos[-1][0]) <= tol:
            grupos[-1][1].append(p)
        else:
            grupos.append([p[1], [p]])
    saida = []
    for y, g in grupos:
        g.sort()
        t, fim = '', None
        for x, _, alt, larg, w in g:
            if fim is not None:
                t += ' | ' if x - fim > 1.5 * alt else ' '
            t += w
            fim = x + larg
        saida.append((round(y, 1), t))
    return saida


def estado(linhas):
    t = ''.join(x for _, x in linhas)
    t = re.sub(r'\s', '', t)
    if len(t) < 20:
        return 'sem_texto'
    ruins = sum(c == '�' or unicodedata.category(c) in ('Co', 'Cc') for c in t)
    letras = sum(c.isalnum() for c in t)
    return 'texto_suspeito' if ruins > 0.05 * len(t) or letras < 0.5 * len(t) else 'com_texto'


def localizar(pdf, saida, pedido=None):
    pdf, saida = Path(pdf), Path(saida)
    dados = pdf.read_bytes()
    sha = hashlib.sha256(dados).hexdigest()
    if b'%PDF-' not in dados[:1024]:
        raise SystemExit(f'ERRO: {pdf.name} nao e PDF (sha256 {sha}). Registre a falta como arquivo_nao_e_pdf.')
    del dados
    exe, versao = achar_pdftotext(pedido)
    brutas, avisos, total = paginas_do_pdf(pdf, exe)
    linhas = {n: linhas_da_pagina(p) for n, p in brutas.items()}
    norm = {n: [normal(t) for _, t in ls] for n, ls in linhas.items()}
    com_ebitda = {n for n, ls in norm.items() if any(PADROES['ebitda'].search(t) for t in ls)}
    perto = {n + d for n in com_ebitda for d in (-1, 0, 1)}
    tab_pag, cand = [], []
    for n, ls in linhas.items():
        cont = {k: sum(bool(p.search(t)) for t in norm[n]) for k, p in PADROES.items()}
        tab_pag.append({'sha256': sha, 'pagina': n, 'estado': estado(ls), 'linhas': len(ls), **cont})
        for i, (y, texto) in enumerate(ls):
            t = norm[n][i]
            cats = [k for k, p in PADROES.items() if p.search(t)]
            tri, ano = bool(TRIMESTRE.search(t)), bool(ANO.search(t))
            if len(TRIMESTRE.findall(t)) + len(ANO.findall(t)) >= 2 or re.search(r'12 meses|doze meses|trimestr', t):
                cats.append('periodo')
            if AJUSTE.search(t):
                cats.append('ajuste')
            if not {'ebitda', 'sigla_parecida'} & set(cats) and (n not in perto or not cats):
                continue
            # a nota colada sai so da lista de numeros; texto_literal fica como impresso e a marca vai para marca_de_nota
            sem_nota = rotulos.NOTA_COLADA.sub(r'\1 ', texto)
            viz = ' '.join(norm[n][max(0, i - 1):i] + norm[n][i + 1:i + 2])
            cand.append({
                'sha256': sha, 'pagina': n, 'linha': i + 1, 'y': y, 'categorias': ';'.join(cats), 'texto_literal': texto,
                'numeros_na_ordem_impressa': ' ; '.join(m.strip() for m in NUMERO.findall(sem_nota.replace('|', ' ¦ '))),
                'marca_de_nota': ' ; '.join(m[1] for m in rotulos.NOTA_COLADA.findall(texto)),
                'rotulo_com_ajuste': 'sim' if AJUSTE.search(t) else 'nao',
                'ajuste_na_linha_vizinha': 'sim' if AJUSTE.search(viz) else 'nao',
                'rotulo_declara_cvm': 'sim' if DECLARA.search(t) else 'nao',
                'margem': 'sim' if MARGEM.search(t) else 'nao',
                'periodo_citado': 'trimestre_e_ano' if tri and ano else 'trimestre' if tri else 'ano' if ano else '',
                'contexto': ' // '.join(x for _, x in ls[max(0, i - 2):i + 3])})
    saida.mkdir(parents=True, exist_ok=True)
    base = saida / sha[:16]
    for nome, regs, vazio in (('paginas', tab_pag, ['sha256', 'pagina']), ('candidatos', cand, ['sha256', 'pagina', 'texto_literal'])):
        with open(f'{base}_{nome}.csv', 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, list(regs[0]) if regs else vazio)
            w.writeheader()
            w.writerows(regs)
    resumo = {
        'arquivo': pdf.name, 'sha256': sha, 'extrator': str(exe), 'versao_extrator': versao, 'paginas': len(linhas),
        'paginas_confirmadas_pelo_pdfinfo': total is not None,
        'paginas_sem_texto': [p['pagina'] for p in tab_pag if p['estado'] == 'sem_texto'],
        'paginas_texto_suspeito': [p['pagina'] for p in tab_pag if p['estado'] == 'texto_suspeito'],
        'paginas_com_ebitda': sorted(com_ebitda),
        'paginas_com_as_quatro_linhas': [p['pagina'] for p in tab_pag if all(p[k] for k in CONCILIACAO)],
        'linhas_candidatas': len(cand),
        'linhas_com_ebitda': sum('ebitda' in c['categorias'].split(';') for c in cand),
        'linhas_com_ebitda_marcadas_com_ajuste': sum('ebitda' in c['categorias'].split(';') and c['rotulo_com_ajuste'] == 'sim' for c in cand),
        'linhas_so_com_sigla_parecida': sum({'ebitda', 'sigla_parecida'} & set(c['categorias'].split(';')) == {'sigla_parecida'} for c in cand),
        'avisos_do_extrator': avisos[:500],
        'lembrete': 'nenhum valor foi escolhido; confira cada linha na pagina do PDF'}
    Path(f'{base}_resumo.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding='utf-8')
    return resumo, tab_pag, cand


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('pdf')
    a.add_argument('--saida', required=True)
    a.add_argument('--pdftotext')
    a = a.parse_args()
    try:
        r, _, cand = localizar(a.pdf, a.saida, a.pdftotext)
    except subprocess.TimeoutExpired as x:
        raise SystemExit(f'ERRO: tempo esgotado ({x.timeout} s) ao ler o PDF. Nada foi gravado.')
    print(json.dumps(r, ensure_ascii=False, indent=1))
    for c in cand:
        print(f"p{c['pagina']} l{c['linha']} [{c['categorias']}] ajuste={c['rotulo_com_ajuste']}/{c['ajuste_na_linha_vizinha']}: {c['texto_literal']}")
