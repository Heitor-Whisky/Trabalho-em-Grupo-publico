import polars as pl
S=["data/research/serie_b3_20261002/series_b3.parquet","data/research/serie_b3_recuperadas_20261003/series_b3.parquet","data/research/serie_b3_v11_20261004/series_b3.parquet","data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet"]
syms=["EUCA4","HOOT4","SHUL4","GFSA3","GRND3","DASA3","LIGT3","LUPA3","PDGR3","IFCM3","RECV3","WDCN3","FIQE3","ONCO3"]
for p in S:
    s=pl.scan_parquet(p)
    cols=s.collect_schema().names()
    print(p, len(cols)); print(cols)
    x=s.filter(pl.col("provider_symbol").is_in([t+".B3" for t in syms])).group_by("provider_symbol").agg(pl.len(),pl.col("date").min().alias("d0"),pl.col("date").max().alias("d1"),pl.col("adjustment_segment").n_unique().alias("nseg")).collect()
    print(x)
