import polars as pl, glob
TK = ["CLSC3","CLSC4","CLSC5","CLSC6","SUZB3","SUZB5","SUZB6","STBP3","STBP4","STBP11","CAMB3","CAMB4","LEVE3","LEVE4",
      "PCAR3","PCAR4","PCAR5","PCAR6","GETI3","GETI4","TIET3","TIET4","TIET11","BRSN3","BRSN4"]
fs = sorted(glob.glob("data/research/cotahist_vista_v11_20261004/anos/*.parquet"))
cal = pl.concat([pl.scan_parquet(f).select("date").unique() for f in fs]).unique().collect().sort("date")
cal.write_parquet(r"C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/e19v/cal.parquet")
df = pl.concat([pl.scan_parquet(f).filter(pl.col("ticker").is_in(TK)) for f in fs]).collect()
df.write_parquet(r"C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/e19v/cot_sub.parquet")
print(df.group_by(["ticker","bdi_code"]).agg(pl.len(), pl.col("date").min().alias("min"), pl.col("date").max().alias("max"), pl.col("short_name").unique().str.join("|").alias("nm"), pl.col("isin").unique().str.join("|").alias("isin")).sort("ticker").to_pandas().to_string())
print(cal.height, cal["date"].min(), cal["date"].max())
