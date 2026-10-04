"""Special-status BDI days and BDI 58 per window, recomputed from the raw COTAHIST rows (by ticker, no series)."""
import os
import polars as pl

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
os.chdir(ROOT)
OUT = os.path.dirname(os.path.abspath(__file__))
KEY = ["company_id", "formation_date"]
w = pl.read_parquet(os.path.join(OUT, "w.parquet"))
bars = pl.read_parquet(os.path.join(OUT, "bars.parquet"))
alerts = pl.read_parquet("data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet")
Q = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "bdi_code"]).with_columns(pl.lit(i).alias("ext")) for i, p in enumerate(Q)])
q = q.with_columns(pl.col("date").str.to_date())
special = q.filter(pl.col("bdi_code").is_in(["05", "06", "07", "08", "58"]))
print("special raw rows:", special.group_by("ext", "bdi_code").len().sort("ext", "bdi_code").to_dicts())
# A) by the panel ticker only (no lineage)
wt = w.with_columns(pl.col("b3_symbol").str.replace(r"\.B3$", "").alias("tk"))
a = wt.select(KEY + ["tk", "entry", "exit"]).join(special.rename({"ticker": "tk"}), on="tk").filter(pl.col("date").is_between(pl.col("entry"), pl.col("exit")))
ra = a.group_by(KEY).agg(pl.col("date").n_unique().alias("days_raw_ticker"), (pl.col("bdi_code") == "58").any().alias("b58_raw"))
# B) by the series' source tickers over the window (lineage), raw rows even when the series has no bar
st = bars.select(pl.col("provider_symbol").alias("b3_symbol"), "source_ticker").unique()
b = w.select(KEY + ["b3_symbol", "entry", "exit"]).join(st, on="b3_symbol").join(special.rename({"ticker": "source_ticker"}), on="source_ticker").filter(
    pl.col("date").is_between(pl.col("entry"), pl.col("exit")))
rb = b.group_by(KEY).agg(pl.col("date").n_unique().alias("days_raw_lineage"))
cmp = alerts.select(KEY + ["dias_situacao_especial", "bdi58_na_janela"]).join(ra, on=KEY, how="left").join(rb, on=KEY, how="left").with_columns(
    pl.col("days_raw_ticker").fill_null(0), pl.col("days_raw_lineage").fill_null(0), pl.col("b58_raw").fill_null(False))
diff = cmp.filter((pl.col("dias_situacao_especial") != pl.col("days_raw_ticker")) | (pl.col("dias_situacao_especial") != pl.col("days_raw_lineage")))
print("windows flagged:", (cmp["dias_situacao_especial"] > 0).sum(), "raw ticker:", (cmp["days_raw_ticker"] > 0).sum(), "raw lineage:", (cmp["days_raw_lineage"] > 0).sum())
print("total days alerts / raw ticker / raw lineage:", cmp["dias_situacao_especial"].sum(), cmp["days_raw_ticker"].sum(), cmp["days_raw_lineage"].sum())
with pl.Config(tbl_rows=40, tbl_width_chars=200):
    print("differences:", diff.height)
    print(diff.join(w.select(KEY + ["b3_symbol", "entry", "exit"]), on=KEY).sort(KEY).head(40))
print("bdi58 alerts vs raw:", cmp.filter(pl.col("bdi58_na_janela") != pl.col("b58_raw")).height, "alerts", cmp["bdi58_na_janela"].sum(), "raw", cmp["b58_raw"].sum())
# special raw rows (in windows) without a series bar on that date
sb = bars.select(pl.col("provider_symbol").alias("b3_symbol"), "date", "source_ticker")
nobar = b.join(sb, on=["b3_symbol", "date", "source_ticker"], how="anti")
print("special raw rows in windows without a series bar:", nobar.height, nobar.group_by("bdi_code").len().to_dicts())
with pl.Config(tbl_rows=20, tbl_width_chars=200):
    print(nobar.select(KEY + ["b3_symbol", "source_ticker", "date", "bdi_code"]).unique().sort(KEY).head(20))
# sample of 12 flagged windows for the record
samp = cmp.filter(pl.col("dias_situacao_especial") > 0).sample(12, seed=7).join(w.select(KEY + ["b3_symbol", "entry", "exit"]), on=KEY)
with pl.Config(tbl_rows=20, tbl_width_chars=200):
    print(samp)
# 277 group: which windows
g277 = cmp.join(w.select(KEY + ["b3_symbol"]), on=KEY).filter((pl.col("dias_situacao_especial") > 0))
cmp.write_parquet(os.path.join(OUT, "bdi_cmp.parquet"))
