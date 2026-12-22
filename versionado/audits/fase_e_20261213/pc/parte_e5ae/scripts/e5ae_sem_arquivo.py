"""Lista os casos sem arquivo baixado (fora dos 163): contraditas da E5ad e sem_posicao_seguinte que cabem na tesouraria, com os atos do índice do IPE. Uso: e5ae_sem_arquivo.py <pasta_ipe> <saida_csv>"""
import sys, zipfile, io, glob, csv, re
sys.stdout.reconfigure(encoding='utf-8')
IPE, OUT = sys.argv[1:3]
CASOS = {'20710': ('ON', '2018-12-31', '915.290', 'contradita na E5ad (movimentação de 2018: cancelamento 0)', '2018-10-01', '2019-03-31'),
         '22799': ('ON', '2014-12-31', '131.520', 'contradita na E5ad (movimentação de 2015: cancelamento 0)', '2014-10-01', '2015-04-30'),
         '20362': ('ON', '2026-09-30', '2.000.000', 'sem_posicao_seguinte, cabe na tesouraria (2026-11)', '2026-09-30', '2026-12-21'),
         '24848': ('ON', '2026-09-30', '6.306.587', 'sem_posicao_seguinte, cabe na tesouraria (2026-11)', '2026-09-30', '2026-12-21')}
achados = {k: [] for k in CASOS}
for z in sorted(glob.glob(IPE + '/ipe_cia_aberta_20*.zip')):
    zf = zipfile.ZipFile(z)
    for n in zf.namelist():
        for r in csv.DictReader(io.TextIOWrapper(zf.open(n), encoding='latin1'), delimiter=';'):
            k = str(int(r['Codigo_CVM'] or 0))
            if k in CASOS:
                d = (r['Data_Referencia'] or r['Data_Entrega'])[:10]
                t = ' | '.join(r[x] or '' for x in ('Categoria', 'Tipo', 'Assunto'))
                if CASOS[k][4] <= d <= CASOS[k][5] and re.search('(?i)cancel', t):
                    m = re.search(r'numProtocolo=(\d+)', r['Link_Download'] or '')
                    achados[k].append(f"{m.group(1) if m else 'sem_protocolo'} {r['Data_Entrega'][:10]} {t[:110]}")
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['company_id', 'especie', 'ref_tesouraria', 'quantidade_cancelada', 'situacao', 'atos_de_cancelamento_no_indice_ipe', 'motivo'])
    for k, v in CASOS.items():
        a = ' || '.join(sorted(set(achados[k])))
        w.writerow([f'BR_CVM_{int(k):06d}', v[0], v[1], v[2], v[3], a, 'ato no índice, não baixado (fora dos 163)' if a else 'nenhum ato de cancelamento no índice do IPE no intervalo'])
        print(k, v[3], '|', a or 'nenhum')
