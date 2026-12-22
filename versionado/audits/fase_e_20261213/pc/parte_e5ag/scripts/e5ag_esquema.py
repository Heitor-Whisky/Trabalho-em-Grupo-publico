"""E5ag: esquema das tabelas do pacote usadas na leitura. Uso: e5ag_esquema.py <pacote>"""
import sys, glob, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
for f in sorted(glob.glob(sys.argv[1] + '/dados/*.parquet')):
    s = pl.read_parquet_schema(f)
    n = os.path.basename(f)
    if any(k in n for k in ('acoes', 'evento', 'capitaliz', 'fre', 'rad', 'descart', 'linha')):
        print(n, len(s), list(s)[:70])
