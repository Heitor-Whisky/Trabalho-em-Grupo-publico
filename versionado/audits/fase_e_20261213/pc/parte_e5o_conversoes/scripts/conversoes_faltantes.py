"""Sucessões de código entre espécies da mesma companhia (curadas e as usadas pela cadeia) que não estão em conversoes_classe nem em conversoes_curadas.csv com data.
Uso: python -I conversoes_faltantes.py <pacote_e5o> <pasta fontes da ff3_v2_25> <saida.csv>"""
import sys, polars as pl; from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; N, F = Path(sys.argv[1]), Path(sys.argv[2])
I = pl.read_parquet(N / 'dados/instrumentos.parquet').select('instrumento_id', 'ticker', 'company_id', 'classe')
S = pl.read_parquet(N / 'dados/sucessoes_instrumentos.parquet')
j = S.join(I.select(c('instrumento_id').alias('instr_origem'), c('company_id').alias('cia'), c('classe').alias('origem_classe')), on='instr_origem').join(I.select(c('instrumento_id').alias('instr_destino'), c('company_id').alias('cia_d'), c('classe').alias('destino_classe')), on='instr_destino')
e = lambda x: pl.when(x == 'ON').then(pl.lit('ON')).when(x.str.starts_with('PN')).then(pl.lit('PN')).otherwise(pl.lit('UNT'))
j = j.filter((c('cia') == c('cia_d')) & (e(c('origem_classe')) != e(c('destino_classe'))))
A = {(r['company_id'][-6:]): r for r in pl.read_parquet(N / 'dados/conversoes_classe.parquet').iter_rows(named=True) if ('ON' == r['classe_origem']) != ('ON' == r['classe_destino'])}
B = {r['company_id'][-6:]: r for r in pl.read_csv(F / 'reorganizacoes/conversoes_curadas.csv', infer_schema_length=0).iter_rows(named=True)}
K = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet')
o = []
for r in j.sort('ultimo_pregao_antigo').iter_rows(named=True):
    k = r['cia'][-6:]; a, b = A.get(k), B.get(k)
    m = K.filter((c('company_id') == r['cia']) & (c('finalidade') == 'mensal') & (c('ano_mes') >= str(r['ultimo_pregao_antigo'])[:7])).sort('ano_mes').head(1)
    o.append({'cia': k, 'de': r['ticker_origem'], 'para': r['ticker_destino'], 'ultimo_pregao': str(r['ultimo_pregao_antigo']), 'k': r['k'], 'prova': r['prova'], 'em_conversoes_classe': None if a is None else a['situacao_razao'], 'em_curadas': None if b is None else ('com data' if b['comprovado_em'] else 'SEM data'),
              'coberta': bool((a and a['situacao_razao'] == 'razao_documentada') or (b and b['comprovado_em'])), 'na_capitalizacao': bool(m.height)})
D = pl.DataFrame(o); D.write_csv(sys.argv[3])
for r in o: print(*r.values())
