import polars as pl
pl.Config(tbl_cols=40, tbl_width_chars=250, fmt_str_lengths=40)
for d in ["serie_b3_20261002","serie_b3_recuperadas_20261003","serie_b3_v11_20261004"]:
    b=pl.read_parquet(f"data/research/{d}/eventos_vinculados.parquet")
    print(d, b.schema); print(b.head(2))
for d in ["eventos_b3_20261002","eventos_b3_recuperadas_20261003","eventos_b3_v11_20261004"]:
    c=pl.read_parquet(f"data/research/{d}/eventos_dinheiro.parquet"); a=pl.read_parquet(f"data/research/{d}/eventos_acoes.parquet")
    print(d, c.schema, c.height); print(a.schema, a.height)
    print(c.head(2)); print(a.head(2))
