"""Setor CVM das 133 chaves, para o recorte com e sem holdings. Grava so chaves e setor.

  python -I -X utf8 setores_da_amostra.py <raiz do repositorio>

Le chaves.csv e, da base de estudo, SO company_id, reference_date, sector e setor_fca_na_data (nenhuma coluna de valor).
D1 (29/11/2026): o medidor so usa setor_fca_na_data. O cadastro fica gravado so para mostrar onde as fontes discordam.
  setor_cadastro    = coluna sector (cadastro atual, igual em todos os anos na maioria das companhias)
  setor_fca_na_data = setor do ultimo FCA recebido pela CVM ate a data de formacao
"""
import csv, hashlib, json, sys
from pathlib import Path
import pyarrow.parquet as pq

AQUI = Path(__file__).resolve().parent
RAIZ = Path(sys.argv[1]).resolve()
BASE = 'data/live/bases/viva_20261125_auditoria/base_principal.parquet'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


origem = sha(RAIZ / BASE)
if origem != json.loads((AQUI.parent / 'insumos_sorteio.json').read_text('utf-8'))['insumos'][BASE]:
    raise SystemExit('PAREI: a base mudou desde o sorteio')
setores = {}
for r in pq.read_table(RAIZ / BASE, columns=['company_id', 'reference_date', 'sector', 'setor_fca_na_data']).to_pylist():
    k, d = r['company_id'], str(r['reference_date'])[:10]
    if d.endswith('-12-31'):
        setores.setdefault((k, d[:4]), set()).add((r['sector'] or '', r['setor_fca_na_data'] or ''))
with open(AQUI / 'chaves.csv', encoding='utf-8-sig', newline='') as f:
    chaves = [(r['company_id'], r['exercicio']) for r in csv.DictReader(f)]
if len(chaves) != 133 or len(set(chaves)) != 133:
    raise SystemExit('PAREI: chaves.csv nao tem 133 chaves unicas')
linhas = []
for k in chaves:
    s = setores.get(k, set())
    if len(s) != 1 or not all(next(iter(s))):
        raise SystemExit(f'PAREI: setor ausente ou repetido com textos diferentes em {k}')
    cad, fca = next(iter(s))
    linhas.append({'company_id': k[0], 'exercicio': k[1], 'setor_cadastro': cad, 'setor_fca_na_data': fca})
saida = AQUI / 'setores_da_amostra.csv'
with open(saida, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(linhas[0]))
    w.writeheader()
    w.writerows(linhas)
man = AQUI / 'insumos_ponderacao.json'
j = json.loads(man.read_text('utf-8')) if man.exists() else {}
j.setdefault('arquivos', {})[saida.name] = sha(saida)
j.setdefault('origem', {})[saida.name] = {BASE: origem, 'chaves.csv': sha(AQUI / 'chaves.csv')}
man.write_text(json.dumps(j, ensure_ascii=False, indent=1), 'utf-8')
h = lambda c: {(r['company_id'], r['exercicio']) for r in linhas if r[c].startswith('Emp. Adm. Part.')}
print('chaves:', len(linhas), '| Emp. Adm. Part. no cadastro:', len(h('setor_cadastro')), '| no FCA na data:', len(h('setor_fca_na_data')),
      '| so em uma das fontes:', len(h('setor_cadastro') ^ h('setor_fca_na_data')))
