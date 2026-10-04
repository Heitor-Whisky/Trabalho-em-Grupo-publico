"""Barras do Yahoo e da COTAHIST em torno de cada dia ex (somente leitura).

Fator do Yahoo f = adjusted_close / close; no dia ex de um provento, 1 - f_antes / f_depois = D / C_anterior
(D implícito = provento que o Yahoo aplicou, em R$ por ação na escala do close do Yahoo).

Uso (da raiz do projeto): python .../yahoo_dia_ex.py
"""
from datetime import date, timedelta

import polars as pl

YAHOO = "data/research/precos_yahoo_20261003/precos.parquet"
COT = "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"

EX = [("BRAP3", "2014-04-29"), ("BRAP4", "2014-04-29"), ("BRAP3", "2020-11-12"), ("BRAP4", "2020-11-12"), ("CSNA3", "2013-11-14"),
      ("VLID3", "2025-03-14"), ("TPIS3", "2023-04-28"), ("GRND3", "2017-04-13"), ("GRND3", "2017-05-03"), ("CYRE3", "2015-04-29"),
      ("LEVE3", "2014-04-24"), ("HBOR3", "2026-01-06")]


def main():
    for t, d in EX:
        d0 = date.fromisoformat(d)
        y = (pl.scan_parquet(YAHOO).filter((pl.col("provider_symbol") == t + ".SA") & pl.col("date").is_between(d0 - timedelta(days=8), d0 + timedelta(days=6)))
             .select("date", "open", "high", "low", "close", "adjusted_close", "volume").collect().sort("date"))
        y = y.with_columns((pl.col("adjusted_close") / pl.col("close")).alias("f"))
        y = y.with_columns((1 - pl.col("f").shift(1) / pl.col("f")).alias("D_sobre_Cant_yahoo"), pl.col("close").shift(1).alias("C_ant_yahoo"))
        y = y.with_columns((pl.col("D_sobre_Cant_yahoo") * pl.col("C_ant_yahoo")).alias("D_implicito_yahoo"))
        c = (pl.scan_parquet(COT.format(d0.year)).filter((pl.col("ticker") == t) & pl.col("date").is_between(pl.lit(str(d0 - timedelta(days=8))), pl.lit(str(d0 + timedelta(days=6)))))
             .select("date", "bdi_code", "share_spec", "open", "low", "high", "close_raw", "quantity", "quote_factor", "dist_number").collect().sort("date"))
        print(f"\n===== {t} ex {d}")
        print(y.write_csv(separator=";", float_precision=6), end="")
        print(c.write_csv(separator=";"), end="")


if __name__ == "__main__":
    main()
