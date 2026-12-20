"""E5p: monta a tabela em Markdown das 33 linhas, a partir de leitura/linhas_33.csv e docs_da_data_33.csv.
Uso: e5p_tabela_33.py <staging>"""
import sys, polars as pl; from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); E = Path(sys.argv[1]) / 'leitura'
A = pl.read_csv(E / 'linhas_33.csv', infer_schema_length=None, try_parse_dates=True).sort('company_id', 'finalidade', 'ano_mes')
n = lambda x: '' if x is None else f'{x:,.0f}'.replace(',', '.')
mi = lambda x: 'NA' if x is None else f'{x / 1e6:,.1f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
dt = lambda x: x.strftime('%d/%m/%Y')
print('| companhia | linha | espécie | valor r3 | valor E5o | valor E5p | tesouraria r3 | tesouraria E5o (FRE, posição) | ITR/DFP usado | data da prova | marca |\n|---|---|---|---|---|---|---|---|---|---|---|')
for r in A.iter_rows(named=True):
    S = r['especies_contraditas'].split(); j = lambda f: '; '.join(f(e) for e in S)
    print('|', ' | '.join([r['company_id'][-6:], ('dez ' if r['finalidade'].startswith('dez') else 'mês ') + r['ano_mes'][5:] + '/' + r['ano_mes'][:4], ' e '.join(S), mi(r['me_r3']), mi(r['me_e5o']), mi(r['me_e5p']), j(lambda e: n(r[f'tes_{e}_r3'])),
          j(lambda e: n(r[f'tes_{e}_e5o'])) + f" ({r['doc_' + S[0] + '_e5o']}, {dt(r['ref_' + S[0] + '_e5o'])})", f"{r['tipo_ON_e5p']} {r['doc_ON_e5p']}, {n(r['tes_ON_e5p'])}" if r['itr_da_data_ON'] else 'nenhum: NA', dt(r[f'data_prova_{S[0]}']), 'sim' if all(r[f'prova_posterior_{e}'] for e in S) else 'NÃO']), '|')
