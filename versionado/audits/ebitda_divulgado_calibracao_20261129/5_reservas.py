"""Lista titulares em falta e as reservas que entram, sem ler colunas de valor."""
import csv, sys
from pathlib import Path
D = Path(sys.argv[1])
COLS = ['company_id', 'reference_date', 'name', 'estrato', 'papel', 'ordem_no_estrato']
amostra = []
with open(D / 'amostra.csv', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        amostra.append({k: r[k] for k in COLS})
falta = []
for n in range(1, 11):
    with open(D / 'leitura' / 'reaplicacao' / f'lote_{n:02d}' / 'comparacao' / 'comparacao.csv', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['situacao_A'] != 'lido' or r['situacao_B'] != 'lido':
                falta.append((r['company_id'], r['exercicio']))
falta.append(('BR_CVM_009512', '2020'))  # Petrobras, exame das duvidas (V10-13, G7)
def ano(a):
    return a['reference_date'][:4]
tit = {(a['company_id'], ano(a)): a for a in amostra if a['papel'] == 'titular'}
print('papeis:', sorted({a['papel'] for a in amostra}))
por_estrato = {}
for k in falta:
    a = tit.get(k)
    if a is None:
        print('TITULAR NAO ACHADO', k); continue
    por_estrato.setdefault(a['estrato'], []).append(a)
out = []
for e, ts in sorted(por_estrato.items()):
    ts.sort(key=lambda a: int(a['ordem_no_estrato']))
    res = sorted([a for a in amostra if a['estrato'] == e and a['papel'] != 'titular'], key=lambda a: int(a['ordem_no_estrato']))
    print(f'estrato {e}: {len(ts)} titulares em falta, {len(res)} reservas')
    for i, t in enumerate(ts):
        r = res[i] if i < len(res) else None
        out.append([e, t['company_id'], ano(t), t['name'], t['ordem_no_estrato'],
                    r['company_id'] if r else 'falta_sem_reserva', ano(r) if r else '', r['name'] if r else '', r['ordem_no_estrato'] if r else '', r['papel'] if r else ''])
w = csv.writer(sys.stdout)
w.writerow(['estrato', 'titular', 'ano', 'nome', 'ordem_tit', 'reserva', 'ano_res', 'nome_res', 'ordem_res', 'papel_res'])
w.writerows(out)
print('faltas:', len(falta))
with open(D / 'reservas_escolhidas.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['company_id', 'companhia', 'exercicio', 'estrato', 'ordem_no_estrato', 'substitui_company_id', 'substitui_exercicio', 'ordem_titular'])
    for o in out:
        if o[5] != 'falta_sem_reserva':
            w.writerow([o[5], o[7], o[6], o[0], o[8], o[1], o[2], o[4]])
