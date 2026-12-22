"""Por ato, acha números de ações perto de 'cancel' e compara com a queda do grupo (0,5%). Uso: e5ae_quantidades.py <saidas_e5ae> <textos.jsonl> <saida_csv>"""
import sys, json, re, csv
sys.stdout.reconfigure(encoding='utf-8')
D, TX, OUT = sys.argv[1:4]
tx = {json.loads(l)['num_protocolo']: re.sub(r'\s+', ' ', json.loads(l)['texto']) for l in open(TX, encoding='utf-8')}
prot = list(csv.DictReader(open(D + '/protocolos.csv', encoding='utf-8')))
NUM = re.compile(r'(\d{1,3}(?:\.\d{3})+|\d{4,})')
rows = []
for p in prot:
    t = tx.get(p['num_protocolo'], ''); q = float(p['q'])
    best = None
    for m in re.finditer(r'(?i)cancel', t):
        jan = t[max(0, m.start() - 250):m.start() + 400]
        for n in NUM.finditer(jan):
            v = float(n.group(1).replace('.', ''))
            if v < 1000 or 1900 <= v <= 2100:
                continue
            d = abs(v - q) / q
            if best is None or d < best[0]:
                i0 = max(0, n.start() - 160); best = (d, v, jan[i0:n.end() + 160])
    rows.append(dict(company_id=p['company_id'], especie=p['especie'], ref_tes=p['ref_tes'], q=q, num_protocolo=p['num_protocolo'], entrega=p['entrega'],
                     categoria=p['Categoria'], tipo=p['Tipo'], assunto=(p['Assunto'] or '')[:100], criterio=p['criterio'], chars=len(t),
                     n_cancel=len(re.findall(r'(?i)cancel', t)), mais_perto=best[1] if best else '', dif=round(best[0], 5) if best else '', trecho=best[2] if best else ''))
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
print(len(rows), 'pares; com número a 0,5%:', sum(1 for r in rows if r['dif'] != '' and r['dif'] <= 0.005))
