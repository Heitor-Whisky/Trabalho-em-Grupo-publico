"""Exploração (somente leitura) dos 10 casos do E04: janela, eventos B3, barras do Yahoo e da COTAHIST no dia ex.

Uso (da raiz do projeto): python data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa/explorar.py [TICKER]
"""
import sys
from datetime import date, timedelta

import polars as pl

J = "data/audits/revisao_v9_20261003/retornos/janelas_comparadas.parquet"
CASH = ["data/research/eventos_b3_20261002/eventos_dinheiro.parquet", "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet"]
STOCK = ["data/research/eventos_b3_20261002/eventos_acoes.parquet", "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet"]
YAHOO = "data/research/precos_yahoo_20261003/precos.parquet"
SERIES = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
COT = "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"

CASOS = [("BRAP3", "2014-03-31"), ("BRAP3", "2020-09-30"), ("CSNA3", "2013-09-30"), ("VLID3", "2024-12-31"), ("TPIS3", "2023-03-31"),
         ("GRND3", "2017-03-31"), ("CYRE3", "2015-03-31"), ("LEVE3", "2014-03-31"), ("HBOR3", "2025-12-31"), ("LUPA3", "2014-06-30")]


def csv(df):
    print(df.write_csv(separator=";"), end="")


def main(only=None):
    for t, f in CASOS:
        if only and t != only:
            continue
        fd = date.fromisoformat(f)
        w = pl.scan_parquet(J).filter((pl.col("ticker") == t) & (pl.col("formation_date") == fd)).collect()
        print(f"\n===== {t} {f}")
        csv(w.select("company_id", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "return_yahoo_adj", "b3_entry_adjusted",
                     "b3_exit_adjusted", "b3_entry_segment", "b3_exit_segment", "situacao_b3", "b3_return", "diff_pp"))
        if w.height == 0:
            entry, exit_ = fd, fd + timedelta(days=100)
        else:
            entry, exit_ = w["entry"][0], w["exit"][0]
        code = t[:4]
        print("-- eventos em dinheiro B3 (código, data com entre formação e saída)")
        for p in CASH:
            c = pl.scan_parquet(p).filter(pl.col("code") == code).collect()
            c = c.with_columns(pl.col("lastDateTimePriorEx").str.slice(0, 10).str.to_date().alias("com"))
            c = c.filter(pl.col("com").is_between(fd - timedelta(days=5), exit_))
            if c.height:
                csv(c.select("code", "typeStock", "corporateAction", "dateApproval", "valueCash", "ratio", "quotedPerShares", "lastDatePriorEx",
                             "dateClosingPricePriorExDate", "closingPricePriorExDate", "corporateActionPrice"))
        print("-- eventos em ações B3")
        for p in STOCK:
            c = pl.scan_parquet(p).filter(pl.col("code") == code).collect()
            c = c.filter(pl.col("lastDatePrior").str.to_date("%d/%m/%Y").is_between(fd - timedelta(days=5), exit_))
            if c.height:
                csv(c)
        print("-- série B3 (barras com evento, marca ex ou quebra na janela)")
        for p in SERIES:
            s = pl.scan_parquet(p).filter((pl.col("provider_symbol") == t + ".B3") & pl.col("date").is_between(entry - timedelta(days=3), exit_)).collect()
            if s.height:
                s2 = s.filter(pl.col("events").is_not_null() | pl.col("break_reason").is_not_null() | (pl.col("ex_marks").fill_null("") != "")
                              | pl.col("distribution_changed").fill_null(False))
                csv(s2.select("date", "source_ticker", "close_raw", "close", "adjusted_close", "volume", "dist_number", "ex_marks", "events",
                              "cash_per_share", "share_ratio", "break_reason", "adjustment_segment", "price_source"))
                print("   n barras:", s.height, " volume zero:", s.filter(pl.col("volume") == 0).height, " segmentos:", s["adjustment_segment"].unique().to_list())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
