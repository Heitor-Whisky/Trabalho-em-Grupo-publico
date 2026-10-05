import polars as pl
pl.Config(tbl_rows=100, tbl_cols=30, tbl_width_chars=300, fmt_str_lengths=40)
for y in [2022,2023]:
    c=pl.read_parquet(f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{y}.parquet")
    x=c.filter(pl.col("ticker").str.starts_with("IFCM"))
    print(x.group_by("ticker","market_type_code","share_spec").agg(pl.len(),pl.col("date").min().alias("a"),pl.col("date").max().alias("b")).sort("ticker"))
    rng = ("2022-08-08","2022-08-24") if y==2022 else ("2023-11-27","2023-12-12")
    print(x.filter(pl.col("date").is_between(pl.lit(rng[0]),pl.lit(rng[1]))&(pl.col("ticker")=="IFCM3")&(pl.col("market_type_code")=="010")).select("date","ticker","bdi_code","share_spec","close_raw","quantity","dist_number","quote_factor").sort("date"))
y=pl.read_parquet("data/research/precos_yahoo_v11_20261004/precos.parquet").filter(pl.col("provider_symbol")=="IFCM3.SA")
print(y.filter(pl.col("date").is_between(pl.date(2022,8,8),pl.date(2022,8,24))|pl.col("date").is_between(pl.date(2023,11,27),pl.date(2023,12,12))).select("date","close","adjusted_close","volume"))
for d in ["eventos_b3_20261002","eventos_b3_recuperadas_20261003","eventos_b3_v11_20261004"]:
    a=pl.read_parquet(f"data/research/{d}/eventos_acoes.parquet").filter(pl.col("code").is_in(["IFCM","FIQE","RECV","ONCO","WDCN","LVTC","EUCA","SHUL","GRND","LIGT","HOOT","PDGR","DASA","LUPA","GFSA"]))
    print(d); print(a.sort("code","lastDatePrior"))
