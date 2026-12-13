"""Conta o que o localizar.py achou nos PDFs de piloto. Mostra SO contagens e variantes do rotulo, com # no lugar de cada algarismo.

  python -I -X utf8 contar_piloto.py pasta_dos_pdfs pasta_piloto_contagens caminho_do_pdftotext
Refaz a extracao de cada PDF e conta, sem os padroes do localizador, as linhas com 'ebitda' ou 'lajida'. Assim, uma linha
perdida pelo padrao aparece. 'antes' aplica a lista de ajustes antiga as mesmas linhas candidatas.
"""
import csv, hashlib, importlib.util, json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('localizar', Path(__file__).resolve().with_name('localizar.py'))
loc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loc)
AJUSTE_ANTIGO = re.compile(r'ajustad|recorrent|normalizad|pro[- ]?forma|gerencia|proporciona|(ex|pre|sem|pos)[- ]?ifrs|covenant|comparav|exclu|sem efeito')
EBITDA_ANTIGO = re.compile(r'\be\s?b\s?i\s?t\s?d\s?a\b|\blajida\b')
CRUA = re.compile(r'\w*(?:ebitda|lajida)\w*')


def normal_antigo(t):
    t = unicodedata.normalize('NFKD', t)
    return re.sub(r'\s+', ' ', ''.join(c for c in t if not unicodedata.combining(c))).strip().lower()


pdfs, piloto, exe = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
tabela, variantes, versoes = [], Counter(), set()
for pdf in sorted(pdfs.glob('*.pdf')):
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    resumo = json.loads((piloto / f'{sha[:16]}_resumo.json').read_text('utf-8'))
    if resumo['sha256'] != sha or resumo['arquivo'] != pdf.name:
        raise SystemExit(f'ERRO: o resumo nao e deste PDF: {pdf.name}')
    versoes.add(resumo['versao_extrator'])
    with open(piloto / f'{sha[:16]}_candidatos.csv', encoding='utf-8-sig', newline='') as f:
        cand = list(csv.DictReader(f))
    listadas = {(int(c['pagina']), int(c['linha'])) for c in cand}
    com = [c for c in cand if 'ebitda' in c['categorias'].split(';')]
    cruas = perdidas = perdidas_antes = ingles = ingles_sem_marca = ingles_sem_marca_antes = parecidas = 0
    for n, palavras in loc.paginas_do_pdf(pdf, exe)[0].items():
        for i, (_, texto) in enumerate(loc.linhas_da_pagina(palavras), 1):
            t = loc.normal(texto)
            achou = CRUA.findall(t)
            if achou:
                cruas += 1
                perdidas += (n, i) not in listadas
                antigo = normal_antigo(texto)
                perdidas_antes += not EBITDA_ANTIGO.search(antigo)
                parecidas += bool(loc.PADROES['sigla_parecida'].search(t))
                # com a normalizacao antiga, a nota aparece; o algarismo vira '#'
                variantes.update(re.sub(r'\d', '#', v) for v in CRUA.findall(antigo))
                if 'adjusted' in t:
                    ingles += 1
                    ingles_sem_marca += not loc.AJUSTE.search(t)
                    ingles_sem_marca_antes += not AJUSTE_ANTIGO.search(antigo)
    tabela.append({
        'arquivo': pdf.name, 'paginas': resumo['paginas'], 'paginas_sem_texto': len(resumo['paginas_sem_texto']),
        'paginas_texto_suspeito': len(resumo['paginas_texto_suspeito']), 'paginas_com_ebitda': len(resumo['paginas_com_ebitda']),
        'linhas_candidatas': len(cand), 'candidatas_com_marca_de_ajuste': sum(c['rotulo_com_ajuste'] == 'sim' for c in cand),
        'candidatas_com_marca_antiga': sum(bool(AJUSTE_ANTIGO.search(loc.normal(c['texto_literal']))) for c in cand),
        'linhas_com_ebitda': len(com), 'ebitda_com_marca_de_ajuste': sum(c['rotulo_com_ajuste'] == 'sim' for c in com),
        'ebitda_com_marca_antiga': sum(bool(AJUSTE_ANTIGO.search(loc.normal(c['texto_literal']))) for c in com),
        'ebitda_com_ajuste_so_na_linha_vizinha': sum(c['rotulo_com_ajuste'] == 'nao' and c['ajuste_na_linha_vizinha'] == 'sim' for c in com),
        'linhas_so_com_sigla_parecida': resumo['linhas_so_com_sigla_parecida'], 'linhas_com_nota_colada': sum(bool(c['marca_de_nota']) for c in cand),
        'linhas_cruas_com_a_sigla': cruas, 'linhas_cruas_fora_da_lista': perdidas,
        'linhas_que_o_padrao_antigo_perdia': perdidas_antes, 'linhas_com_a_sigla_e_sigla_parecida': parecidas,
        'linhas_com_adjusted': ingles, 'adjusted_sem_marca': ingles_sem_marca, 'adjusted_sem_marca_antiga': ingles_sem_marca_antes, 'avisos_do_extrator': int(bool(resumo['avisos_do_extrator']))})
total = {'arquivo': f'TOTAL ({len(tabela)} PDFs)'} | {k: sum(r[k] for r in tabela) for k in tabela[0] if k != 'arquivo'}
with open(piloto / 'contagens.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(total))
    w.writeheader()
    w.writerows([*tabela, total])
(piloto / 'variantes_do_rotulo.json').write_text(json.dumps(dict(variantes.most_common()), ensure_ascii=False, indent=1), encoding='utf-8')
for r in [*tabela, total]:
    print(' | '.join(f'{k}={v}' for k, v in r.items()))
print('variantes (# = algarismo):', dict(variantes.most_common()))
print('extrator:', sorted(versoes))

# que termos novos criaram marca onde a lista antiga nao marcava (so o termo, sem algarismos)
novos = {'ebitda': Counter(), 'outras': Counter()}
for arq in sorted(piloto.glob('*_candidatos.csv')):
    with open(arq, encoding='utf-8-sig', newline='') as f:
        for c in csv.DictReader(f):
            t = loc.normal(c['texto_literal'])
            m = loc.AJUSTE.search(t)
            if m and not AJUSTE_ANTIGO.search(t):
                novos['ebitda' if 'ebitda' in c['categorias'].split(';') else 'outras'][re.sub(r'\d', '', m[0])] += 1
novos = {k: dict(v.most_common()) for k, v in novos.items()}
(piloto / 'termos_novos.json').write_text(json.dumps(novos, ensure_ascii=False, indent=1), encoding='utf-8')
print('termos novos:', novos)
