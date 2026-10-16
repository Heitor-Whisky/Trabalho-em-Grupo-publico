"""Independent recomputation of the window alerts from raw files (review, read-only)."""
import os, sys, json
import polars as pl

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
os.chdir(ROOT)
OUT = os.path.dirname(os.path.abspath(__file__))
F = "data/audits/formacao_v9_20261003/resultado_sem_correcoes/"
KEY = ["company_id", "formation_date"]

alerts = pl.read_parquet("data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet")
r = pl.read_parquet(F + "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status",
                                                                     "entry_price_source", "exit_price_source"])
p = pl.read_parquet(F + "painel_formacao.parquet", columns=KEY + ["ticker"])
w = r.join(p, on=KEY, how="left").filter(pl.col("return_yahoo_adj").is_not_null()).with_columns(
    pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.col("provider_symbol")).otherwise(pl.col("ticker") + ".B3").alias("b3_symbol"))
print("windows with return:", w.height, "alerts:", alerts.height)
print("source mix:", w.group_by("entry_price_source", "exit_price_source").len().to_dicts())
# keys identical
print("anti alerts->w", alerts.join(w, on=KEY, how="anti").height, "anti w->alerts", w.join(alerts, on=KEY, how="anti").height)
# ticker vs provider symbol
print("yahoo provider != ticker+.SA:", w.filter(~pl.col("provider_symbol").str.ends_with(".B3") & (pl.col("provider_symbol") != pl.col("ticker") + ".SA")).select(
    "provider_symbol", "ticker").unique().head(10).to_dicts())
print("b3 provider != ticker+.B3:", w.filter(pl.col("provider_symbol").str.ends_with(".B3") & (pl.col("provider_symbol") != pl.col("ticker") + ".B3")).select(
    "provider_symbol", "ticker").unique().head(10).to_dicts())
w.write_parquet(os.path.join(OUT, "w.parquet"))

SER = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
cols = ["provider_symbol", "date", "source_ticker", "isin", "company_id", "share_type", "dist_number", "ex_marks", "distribution_changed",
        "ratio_event", "cash_event", "break_reason", "events", "close", "close_raw", "cash_per_share", "share_ratio", "log_gross", "volume", "adjustment_segment"]
syms = w["b3_symbol"].unique().to_list()
bars = pl.concat([pl.read_parquet(SER[0], columns=cols).with_columns(pl.lit(0).alias("build")),
                  pl.read_parquet(SER[1], columns=cols).with_columns(pl.lit(1).alias("build"))]).filter(pl.col("provider_symbol").is_in(syms))
bars.write_parquet(os.path.join(OUT, "bars.parquet"))
print("bars", bars.height)
