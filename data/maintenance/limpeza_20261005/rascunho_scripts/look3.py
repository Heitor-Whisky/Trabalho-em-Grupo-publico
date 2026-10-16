import polars as pl
y=pl.scan_parquet("data/research/precos_yahoo_v11_20261004/precos.parquet")
print(y.collect_schema())
syms=["EUCA4","HOOT4","SHUL4","GFSA3","GRND3","DASA3","LIGT3","LUPA3","PDGR3","IFCM3","RECV3","WDCN3","FIQE3","ONCO3"]
print(y.filter(pl.col("provider_symbol").is_in([t+".SA" for t in syms]+["^BVSP"])).group_by("provider_symbol").agg(pl.len(),pl.col("date").min().alias("a"),pl.col("date").max().alias("b")).collect())
c=pl.read_parquet("data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2012.parquet")
print(c.schema); print(c.filter(pl.col("ticker")=="EUCA4").head(3))
y9=pl.scan_parquet("data/research/precos_yahoo_20261003/precos.parquet")
print(y9.filter(pl.col("provider_symbol").is_in([t+".SA" for t in syms])).group_by("provider_symbol").agg(pl.len()).collect())
