"""Q1, passo 0: monta a lista de versões do FRE a baixar do RAD (zip inteiro), pela lista.csv da coleta de 10/12/2026.
Vigente no fim de um dia = a última versão (qualquer ano de referência) entregue até aquele dia."""
import csv, re
from datetime import date, timedelta
from pathlib import Path
import io, zipfile
# catálogo completo das versões: o índice dos dados abertos (fre_cia_aberta_AAAA.csv, todas as versões entregues), não a lista.csv da coleta
# (esta só tem as versões que tocam linhas da base). Cópia local de 07/12/2026.
F = []
for y in range(2010, 2027):
    z = zipfile.ZipFile(f'C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_{y}.zip')
    for r in csv.DictReader(io.TextIOWrapper(z.open(f'fre_cia_aberta_{y}.csv'), encoding='latin-1'), delimiter=';'):
        F.append({'id_rad': r['ID_DOC'], 'company_id': 'BR_CVM_' + r['CD_CVM'].zfill(6), 'cnpj14': re.sub(r'\D', '', r['CNPJ_CIA']), 'tipo_doc': 'FRE',
                  'data_referencia': r['DT_REFER'], 'ano_fre': r['DT_REFER'][:4], 'versao': r['VERSAO'], 'data_entrega': r['DT_RECEB']})
L = F
def vig(cid, d):
    c = sorted([r for r in F if r['company_id'] == cid and r['data_entrega'] <= d], key=lambda r: (r['data_entrega'], int(r['id_rad'])))
    return c[-1] if c else None
def prim(cid):
    c = sorted([r for r in F if r['company_id'] == cid], key=lambda r: (r['data_entrega'], int(r['id_rad'])))
    return c[0] if c else None
def fim_mes(am):
    y, m = map(int, am.split('-')); d = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1); return d.isoformat()
pedidos = []
def add(r, motivo):
    if r: pedidos.append(dict(r, motivo=motivo))
# 008427: as versões vigentes nos 9 meses da trava (classificacao_p10)
for am, idr in [('2014-01', '31714'), ('2014-10', '38621'), ('2015-10', '48136'), ('2015-11', '51990')]:
    add(next(r for r in F if r['id_rad'] == idr), f'008427 vigente em {am} (P10)')
for am in ['2014-01', '2014-02', '2014-03', '2014-10', '2014-11', '2014-12', '2015-10', '2015-11', '2015-12']:
    add(vig('BR_CVM_008427', fim_mes(am)), f'008427 vigente em {am} (catálogo completo)')
# units pendentes: vigente no início da unit (ou o primeiro FRE) e no fim
UN = {'BR_CVM_006505': ('VVAR11', '2013-12-16', '2018-11-23'), 'BR_CVM_014311': ('CPLE11', '2021-04-26', '2023-12-22'),
      'BR_CVM_017973': ('KROT11', '2010-01-04', '2012-12-04'), 'BR_CVM_020257': ('TAEE11', '2012-05-29', '2026-12-04'),
      'BR_CVM_022551': ('ABRE11', '2011-07-26', '2014-09-25'), 'BR_CVM_017892': ('STBP11', '2010-01-04', '2016-08-19'),
      'BR_CVM_019100': ('CTAX11', '2013-05-13', '2016-04-20')}
for cid, (u, ini, fim) in UN.items():
    add(vig(cid, ini) or prim(cid), f'{u} início ({ini})'); add(vig(cid, fim), f'{u} fim ({fim})')
# CTAX11: desvio em 2015-2016 -> também o vigente no fim de 2015
add(vig('BR_CVM_019100', '2015-12-31'), 'CTAX11 2015-12')
# Renova: 2013-08 e 2015-08 a 2016-04
for am in ['2013-08'] + [f'2015-{m:02d}' for m in range(8, 13)] + [f'2016-{m:02d}' for m in range(1, 5)]:
    add(vig('BR_CVM_021636', fim_mes(am)), f'021636 vigente em {am}')
# 008605: todas as versões ref 2014 e 2015 (e a vigente no fim de 2016, para o 17.3 de 2016)
for r in F:
    if r['company_id'] == 'BR_CVM_008605' and r['ano_fre'] in ('2014', '2015', '2016'):
        add(r, f"008605 ref {r['ano_fre']} v{r['versao']}")
vistos = {}
for p in pedidos:
    if p['id_rad'] in vistos: vistos[p['id_rad']]['motivo'] = '; '.join(sorted(set(vistos[p['id_rad']]['motivo'].split('; ') + [p['motivo']])))
    else: vistos[p['id_rad']] = dict(p)
campos = list(L[0].keys()) + ['motivo']
with open('saida/q1_0_lista.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, campos); w.writeheader(); [w.writerow({k: v[k] for k in campos}) for v in vistos.values()]
for v in vistos.values(): print(v['id_rad'], v['company_id'], v['ano_fre'], v['versao'], v['data_entrega'], v['motivo'])
print(len(vistos))
