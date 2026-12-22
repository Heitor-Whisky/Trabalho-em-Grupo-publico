"""E5ac: colunas e tamanhos das saídas do e04 na _r34 e na e5ac2."""
import sys, glob, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
r34, novo = sys.argv[1], sys.argv[2]
for f in sorted(glob.glob(novo + '/dados/*.parquet')):
    n = os.path.basename(f); a = r34 + '/dados/' + n
    dn = pl.read_parquet(f); da = pl.read_parquet(a) if os.path.exists(a) else None
    print(n, dn.shape, None if da is None else da.shape, 'colunas novas:', sorted(set(dn.columns) - set(da.columns)) if da is not None else '-')
d = pl.read_parquet(novo + '/dados/capitalizacao_documental.parquet')
print(d.columns)
print(d.group_by('finalidade').len())
for c in d.columns:
    if 'contempor' in c or 'serie' in c or 'defasada' in c or 'prova' in c: print(c, d[c].dtype, d[c].drop_nulls().head(3).to_list())
