import sys, polars as pl
sys.stdout.reconfigure(encoding='utf-8')
p = sys.argv[1] + '/dados/'
for n in ('capitalizacao_documental', 'acoes_docs_fluxos', 'acoes_docs_tesouraria', 'acoes_docs_emitidas', 'eventos_ledger'):
    print(n, pl.read_parquet_schema(p + n + '.parquet').names())
print(pl.read_csv('C:/motor_execucoes/fase_e_20261214/e5ab/saidas/p1_delta_acima_1pct.csv', n_rows=2).columns)
