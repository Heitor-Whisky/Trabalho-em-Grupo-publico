"""Independent extraction for the 14 windows: Yahoo, B3 series, raw COTAHIST, raw B3 events, Ibovespa."""
import datetime as dt
import math
import sys
from pathlib import Path

import polars as pl

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
OUT = Path(__file__).resolve().parent
R = ROOT / "data/research"
WINDOWS = [("BR_CVM_010456", "2025-09-30", "ALPA3"), ("BR_CVM_002437", "2018-09-30", "AXIA3"), ("BR_CVM_018724", "2014-03-31", "BRAP3"),
           ("BR_CVM_025232", "2024-03-31", "CASH3"), ("BR_CVM_004537", "2025-09-30", "CGRA4"), ("BR_CVM_018660", "2024-03-31", "CPFE3"),
           ("BR_CVM_023310", "2023-03-31", "CVCB3"), ("BR_CVM_020770", "2014-09-30", "EZTC3"), ("BR_CVM_020788", "2025-06-30", "MBRF3"),
           ("BR_CVM_022012", "2026-03-31", "MILS3"), ("BR_CVM_021040", "2024-09-30", "SYNE3"), ("BR_CVM_020028", "2024-12-31", "VLID3"),
           ("BR_CVM_016632", "2014-06-30", "DEXP3"), ("BR_CVM_019330", "2023-03-31", "TPIS3")]

ret = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet",
                      columns=["company_id", "formation_date", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "return_yahoo_adj", "return_status"])
cal = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/calendario.parquet").select("date").sort("date")
tick = [t for _, _, t in WINDOWS]
b3sym = [t + ".B3" for t in tick]
cols = ["provider_symbol", "date", "source_ticker", "close", "close_raw", "volume", "adjusted_close", "cash_per_share", "share_ratio", "events",
        "ex_marks", "distribution_changed", "break_reason", "adjustment_segment", "dist_number", "log_gross", "isin"]
ser = pl.concat([pl.scan_parquet(R / "serie_b3_20261002/series_b3.parquet").select(cols).filter(pl.col("provider_symbol").is_in(b3sym)).collect(),
                 pl.scan_parquet(R / "serie_b3_recuperadas_20261003/series_b3.parquet").select(cols).filter(pl.col("provider_symbol").is_in(b3sym)).collect()])
src = ser["source_ticker"].unique().to_list()
qc = ["ticker", "date", "bdi_code", "close_raw", "quote_factor", "share_spec", "dist_number", "quantity", "volume", "open", "high", "low"]
quotes = pl.concat([pl.scan_parquet(R / "cotahist_b3_20261002/cotacoes.parquet").select(qc).filter(pl.col("ticker").is_in(src)).collect(),
                    pl.scan_parquet(R / "cotahist_b3_recuperadas_20261003/cotacoes.parquet").select(qc).filter(pl.col("ticker").is_in(src)).collect()]
                   ).with_columns(pl.col("date").str.to_date()).unique(["ticker", "date", "bdi_code", "close_raw", "quote_factor"]).sort("ticker", "date")
ysyms = ret.filter(pl.col("company_id").is_in([c for c, _, _ in WINDOWS]))["provider_symbol"].unique().to_list() + ["^BVSP"]
yahoo = pl.scan_parquet(R / "precos_yahoo_20261003/precos.parquet").select("provider_symbol", "date", "close", "adjusted_close", "volume").filter(
    pl.col("provider_symbol").is_in(ysyms)).collect()
ibov = yahoo.filter(pl.col("provider_symbol") == "^BVSP").select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")
codes = sorted({t[:4] for t in src})
cash = pl.concat([pl.read_parquet(R / d / "eventos_dinheiro.parquet").filter(pl.col("code").is_in(codes)).with_columns(pl.lit(d).alias("src"))
                  for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]], how="diagonal_relaxed")
stock = pl.concat([pl.read_parquet(R / d / "eventos_acoes.parquet").filter(pl.col("code").is_in(codes)).with_columns(pl.lit(d).alias("src"))
                   for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]], how="diagonal_relaxed")
cash = cash.with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("com"))
stock = stock.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("com"))
ser.write_parquet(OUT / "ser.parquet"); quotes.write_parquet(OUT / "quotes.parquet"); yahoo.write_parquet(OUT / "yahoo.parquet")
cash.write_parquet(OUT / "cash.parquet"); stock.write_parquet(OUT / "stock.parquet")
print(ser.height, quotes.height, yahoo.height, cash.height, stock.height)
