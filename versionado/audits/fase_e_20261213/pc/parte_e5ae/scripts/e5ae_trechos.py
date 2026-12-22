"""Para cada grupo, junta os trechos com 'cancel' dos atos baixados (para leitura). Uso: e5ae_trechos.py <saidas_e5ae> <textos.jsonl> <saida_txt>"""
import sys, json, re, csv
sys.stdout.reconfigure(encoding='utf-8')
D, TX, OUT = sys.argv[1:4]
tx = {}
for l in open(TX, encoding='utf-8'):
    r = json.loads(l); tx[r['num_protocolo']] = re.sub(r'\s+', ' ', r['texto'])
prot = list(csv.DictReader(open(D + '/protocolos.csv', encoding='utf-8')))
grp = list(csv.DictReader(open(D + '/grupos.csv', encoding='utf-8')))
with open(OUT, 'w', encoding='utf-8') as fo:
    for k, g in enumerate(grp):
        key = (g['company_id'], g['especie'], g['ref_tes'], g['q'])
        fo.write(f"\n######## G{k:02d} {g['company_id']} {g['especie']} ref_tes={g['ref_tes']} queda={float(g['q']):,.0f} linhas={g['linhas']} {g['ini']}..{g['fim']} a_min={g['a_min']} ref_anc_max={g['ref_anc_max']} classes={g['classes']}\n")
        for p in sorted([p for p in prot if (p['company_id'], p['especie'], p['ref_tes'], p['q']) == key], key=lambda p: p['entrega']):
            t = tx.get(p['num_protocolo'], '')
            fo.write(f"  -- {p['num_protocolo']} entrega={p['entrega']} {p['Categoria']}/{p['Tipo']}: {(p['Assunto'] or '')[:90]} [{p['criterio']}] chars={len(t)}\n")
            hits = [m.start() for m in re.finditer(r'(?i)cancel', t)]
            ult = -999
            n = 0
            for h in hits:
                if h - ult < 300:
                    continue
                ult = h; n += 1
                if n > 4:
                    break
                fo.write('     > ' + t[max(0, h - 220):h + 330] + '\n')
print('ok')
