import polars as pl, glob
for f in sorted(glob.glob("data/maintenance/*/removidos.parquet")):
    df = pl.read_parquet(f)
    col = [c for c in df.columns if df[c].dtype == pl.Utf8]
    hit = df.filter(pl.any_horizontal([pl.col(c).str.contains("travas") for c in col]))
    print(f, df.shape, df.columns, "hits:", hit.height)
    if hit.height:
        print(hit.head(5))
