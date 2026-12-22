"""Para cada grupo e ato, acha a frase de cancelamento com quantidade e o efeito (aprovado / proposta / programa). Uso: e5ae_candidatos.py <saidas_e5ae> <textos.jsonl> <saida_csv>"""
import sys, json, re, csv
sys.stdout.reconfigure(encoding='utf-8')
D, TX, OUT = sys.argv[1:4]
T = {}
for l in open(TX, encoding='utf-8'):
    r = json.loads(l); T[r['num_protocolo']] = re.sub(r'\s+', ' ', r['texto'])
prot = list(csv.DictReader(open(D + '/protocolos.csv', encoding='utf-8')))
NUM = re.compile(r'(\d{1,3}(?:\.\d{3})+)')
APROV = re.compile(r'(?i)(aprov\w*|autoriz\w*|deliberou|deliberaram|realizou|cancelar,|foi aprovad\w*|fica aprovad\w*)[^.]{0,120}$')
PROP = re.compile(r'(?i)(propost\w*|deliberar sobre|propõe|examinou)[^.]{0,160}$')
PROG = re.compile(r'(?i)(adquirid\w*|recompra|poderá|quando (este )?atingir)[^.]{0,120}$')
rows = []
for p in prot:
    t = T.get(p['num_protocolo'], ''); q = float(p['q'])
    for m in re.finditer(r'(?i)cancel\w*', t):
        jan0 = max(0, m.start() - 200)
        for n in NUM.finditer(t, m.start(), min(len(t), m.end() + 140)):
            v = float(n.group(1).replace('.', ''))
            if abs(v - q) / q > 0.005:
                continue
            antes = t[jan0:m.end()]
            ef = 'cancelamento_aprovado' if APROV.search(antes) else 'proposta_a_assembleia' if PROP.search(antes) else 'so_programa_de_recompra' if PROG.search(antes) else 'outro'
            rows.append(dict(company_id=p['company_id'], especie=p['especie'], ref_tes=p['ref_tes'], q=q, num_protocolo=p['num_protocolo'], entrega=p['entrega'],
                             categoria=p['Categoria'], tipo=p['Tipo'], assunto=(p['Assunto'] or '')[:120], quantidade=v, efeito=ef, trecho=t[max(0, m.start() - 120):n.end() + 60]))
            break
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
print(len(rows))
