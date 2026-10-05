# Varredura independente 2 (verificador E02): usa a serie B3 por linhagem (ticker historico) para
# cobrir as janelas cujo ticker atual nao existe na COTAHIST na entrada (renomeacoes).
import polars as pl, sys
OUT = sys.argv[1]
B = "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
base = (pl.scan_parquet(B).filter(pl.col("included_main"))
        .select("company_id", "formation_date", "ticker", "provider_symbol", "entry_date", "exit_date", "return_future_pct")
        .collect().with_columns(pl.col("entry_date").dt.date(), pl.col("exit_date").dt.date(), pl.col("formation_date").dt.date(),
                                pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("psb3")))
ser = pl.concat([pl.scan_parquet(p).select("provider_symbol", "ticker", "date", "close_raw", "dist_number", "events", "break_reason").collect()
                 for p in ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]])
ser = ser.unique(["provider_symbol", "date"], keep="first").sort("provider_symbol", "date")
ser = ser.with_columns((pl.col("close_raw") / pl.col("close_raw").shift(1).over("provider_symbol") - 1).alias("r_bruto"),
                       ((pl.col("dist_number") != pl.col("dist_number").shift(1).over("provider_symbol")) |
                        (pl.col("ticker") != pl.col("ticker").shift(1).over("provider_symbol"))).alias("mudou"),
                       pl.col("ticker").shift(1).over("provider_symbol").alias("ticker_ant"))
ev = ser.filter(pl.col("mudou").fill_null(False))
ya = pl.concat([pl.scan_parquet(p).select("provider_symbol", "date", "adjusted_close").collect()
                for p in ["data/research/precos_yahoo_20261003/precos.parquet", "data/research/precos_yahoo_20261002/precos.parquet"]])
ya = ya.unique(["provider_symbol", "date"], keep="first").sort("provider_symbol", "date")
ya = ya.with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1).over("provider_symbol") - 1).alias("r_yahoo"))
j = base.join(ev.rename({"provider_symbol": "psb3", "ticker": "ticker_hist"}), on="psb3", how="inner").filter(
    (pl.col("date") > pl.col("entry_date")) & (pl.col("date") <= pl.col("exit_date")))
j = j.join(ya.select("provider_symbol", "date", "r_yahoo"), on=["provider_symbol", "date"], how="left")
j = j.with_columns(((1 + pl.col("r_yahoo")) / (1 + pl.col("r_bruto"))).alias("fator_yahoo_dia"))
print("janelas com serie B3:", base.join(ser.select(pl.col("provider_symbol").alias("psb3")).unique(), on="psb3").height, "| dias evento:", j.height)
c = j.filter((pl.col("r_bruto") <= -0.08) & ((pl.col("fator_yahoo_dia") - 1).abs() < 0.02)).sort("r_bruto")
with pl.Config(tbl_rows=200, tbl_width_chars=250):
    print(c.select("ticker", "ticker_hist", "ticker_ant", "formation_date", "date", "r_bruto", "r_yahoo", "events", "break_reason", "return_future_pct"))
c.write_csv(f"{OUT}/varredura_indep2_queda_nao_ajustada.csv")
t = j.filter(pl.col("ticker_hist") != pl.col("ticker_ant"))
with pl.Config(tbl_rows=200, tbl_width_chars=250):
    print("trocas de ticker dentro de janelas incluidas:", t.height)
    print(t.select("ticker", "ticker_ant", "ticker_hist", "formation_date", "date", "r_bruto", "r_yahoo", "events", "break_reason", "return_future_pct").sort("date"))
t.write_csv(f"{OUT}/varredura_indep2_trocas_ticker.csv")
