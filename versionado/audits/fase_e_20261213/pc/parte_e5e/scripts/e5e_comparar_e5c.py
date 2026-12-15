"""E5e, comparação com a E5c: as quatro saídas do gerador (tesouraria_conferida_proposta.json, erro_provado_proposto.csv,
erro_provado_datas_proposto.csv, para_leitura.csv), nos dois modos, linha a linha e campo a campo. Cada diferença é classificada:
- igual;
- so_versao_da_regra: só muda o nome da regra no texto (tesouraria_prova_20261214 -> tesouraria_prova_20261215);
- so_formato_do_numero: além disso, só muda a formatação do número na nota do módulo ("27.151.000 para 27.151" na E5c,
  "27,151,000 para 27,151.000" em tesouraria_registro.linha), com o mesmo valor;
- sha_linha_segue_o_texto: o sha_linha da data da prova muda porque o texto mudou só como acima;
- outra: qualquer outra (listada por inteiro).
Uso: python e5e_comparar_e5c.py <pasta de trabalho da E5e> <pasta parte_e5c>"""
import json, re, sys
from pathlib import Path
import polars as pl
W, C5 = Path(sys.argv[1]), Path(sys.argv[2])
O = W / 'comparacao'; O.mkdir(exist_ok=True)
NOTA_BR = re.compile(r'(ON|PN): tesouraria ([\d.]+(?:,\d+)?) para ([\d.]+(?:,\d+)?)')
NOTA_EN = re.compile(r'(ON|PN): tesouraria ([\d,]+(?:\.\d+)?) para ([\d,]+(?:\.\d+)?)')


def br(s):
    return float(s.replace('.', '').replace(',', '.'))


def en(s):
    return float(s.replace(',', ''))


def canon(txt, novo):
    t = (txt or '').replace('tesouraria_prova_20261215', 'tesouraria_prova_20261214')
    v1 = t
    rx, conv = (NOTA_EN, en) if novo else (NOTA_BR, br)
    t = rx.sub(lambda m: f'{m.group(1)}: tesouraria <{conv(m.group(2)):.3f}> para <{conv(m.group(3)):.3f}>', t)
    return v1, t


def classe(a, b):
    if a == b:
        return 'igual'
    a1, a2 = canon(a, False)
    b1, b2 = canon(b, True)
    if a1 == b1:
        return 'so_versao_da_regra'
    if a2 == b2:
        return 'so_formato_do_numero'
    return 'outra'


def comparar(nome, velho, novo, chave):
    rows = []
    kv = {tuple(r[k] for k in chave): r for r in velho}
    kn = {tuple(r[k] for k in chave): r for r in novo}
    for k in sorted(set(kv) | set(kn), key=str):
        if k not in kn or k not in kv:
            rows.append({'arquivo': nome, 'chave': json.dumps(k, ensure_ascii=False), 'campo': '*', 'classe': 'so_e5c' if k in kv else 'so_e5e',
                         'e5c': json.dumps(kv.get(k), ensure_ascii=False)[:3000], 'e5e': json.dumps(kn.get(k), ensure_ascii=False)[:3000]})
            continue
        for campo in sorted(set(kv[k]) | set(kn[k])):
            a, b = kv[k].get(campo), kn[k].get(campo)
            cl = classe(None if a is None else str(a), None if b is None else str(b))
            if cl != 'igual':
                rows.append({'arquivo': nome, 'chave': json.dumps(k, ensure_ascii=False), 'campo': campo, 'classe': cl,
                             'e5c': None if cl != 'outra' else str(a)[:3000], 'e5e': None if cl != 'outra' else str(b)[:3000]})
    return rows, len(kv), len(kn)


def ler_csv(p):
    return pl.read_csv(p, infer_schema_length=0).to_dicts() if p.is_file() else []


out, resumo = [], {}
for modo in ('sem_registro', 'registro'):
    novo, velho = W / 'data' / modo, C5 / modo
    pares = [('tesouraria_conferida_proposta.json', json.load(open(velho / 'tesouraria_conferida_proposta.json', encoding='utf8'))['tesouraria_conferida'],
              json.load(open(novo / 'tesouraria_conferida_proposta.json', encoding='utf8'))['tesouraria_conferida'], ['company_id', 'documento']),
             ('erro_provado_proposto.csv', ler_csv(velho / 'erro_provado_proposto.csv'), ler_csv(novo / 'erro_provado_proposto.csv'), ['company_id', 'ano_mes', 'camada']),
             ('erro_provado_datas_proposto.csv', ler_csv(velho / 'erro_provado_datas_proposto.csv'), ler_csv(novo / 'erro_provado_datas_proposto.csv'),
              ['arquivo', 'company_id', 'ano_mes', 'camada']),
             ('para_leitura.csv', ler_csv(velho / 'para_leitura.csv'), ler_csv(novo / 'para_leitura.csv'), ['company_id', 'documento', 'classe', 'ano_mes', 'tipo'])]
    textos = {}
    for nome, v, n, chave in pares:
        rows, nv, nn = comparar(nome, v, n, chave)
        for r in rows:
            r['modo'] = modo
        if nome == 'erro_provado_proposto.csv':
            textos = {r['chave']: r['classe'] for r in rows if r['campo'] == 'motivo'}
        if nome == 'erro_provado_datas_proposto.csv':  # o sha_linha resume documento, sha256 e motivo: muda quando o motivo muda
            for r in rows:
                kk = json.dumps(json.loads(r['chave'])[1:4], ensure_ascii=False)
                if r['campo'] == 'sha_linha' and textos.get(kk) in ('so_versao_da_regra', 'so_formato_do_numero'):
                    r['classe'] = 'sha_linha_segue_o_texto'
        out += rows
        resumo[f'{modo}/{nome}'] = {'e5c': nv, 'e5e': nn, 'diferencas': {}}
        for r in rows:
            d = resumo[f'{modo}/{nome}']['diferencas']
            d[r['classe']] = d.get(r['classe'], 0) + 1
pl.DataFrame(out, schema={k: pl.String for k in ('modo', 'arquivo', 'chave', 'campo', 'classe', 'e5c', 'e5e')}).write_csv(O / 'diferencas_e5c_e5e.csv')
json.dump(resumo, open(O / 'comparacao_e5c_e5e.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print(json.dumps(resumo, ensure_ascii=False, indent=1))
