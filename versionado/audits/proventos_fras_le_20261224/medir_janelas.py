"""O retorno das janelas da FRAS3 na base da v17 (Yahoo) contra a série da B3 com os proventos lidos nos balanços. Não muda nada: só mede.

    python versionado/audits/proventos_fras_le_20261224/medir_janelas.py <series_b3.parquet, das séries canônicas de 23/12/2026>

Da série usa só os preços, as marcas e a data de cada pregão, e a bonificação de 25% de 14/04/2014, que a B3 registra; o dinheiro vem de eventos_documentados.csv. Grava
``janelas.csv``, com a janela vazia onde ainda falta provento."""
import csv
import sys
from pathlib import Path

import polars as pl

from marketdata.live import market
from marketdata.services.b3_total_return import cash_events, stock_events, total_return

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMPANY, SYMBOL = "BR_CVM_006211", "FRAS3.B3"


def series(path):
    bars = pl.read_parquet(path).filter(pl.col("provider_symbol") == SYMBOL).sort("date")
    mark = pl.col("ex_marks").fill_null("")
    bars = bars.with_columns(share_spec=pl.col("share_type") + pl.when(mark != "").then(" E" + mark).otherwise(pl.lit("")))
    cash, _ = market.documented_records(ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv", bars)
    isin = bars["isin"][-1]
    bonus = {"company_id": COMPANY, "isinCode": isin, "label": "BONIFICACAO", "factor": "25", "lastDatePrior": "14/04/2014", "approvedOn": "14/04/2014", "assetIssued": isin}
    columns = ["provider_symbol", "company_id", "share_type", "isin", "date", "close", "source_ticker", "dist_number", "share_spec"]
    return total_return(bars.select(columns), cash_events([c for c in cash if c["company_id"] == COMPANY]), stock_events([bonus]), marker_breaks=True, cash_formula="canonical")[0]


if __name__ == "__main__":
    s = series(sys.argv[1])
    base = pl.read_parquet(ROOT / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet").filter((pl.col("company_id") == COMPANY) & (pl.col("ticker") == "FRAS3"))
    price = dict(s.select("date", "adjusted_close").iter_rows())
    breaks = s.filter(pl.col("break_reason").is_not_null())["date"].to_list()
    rows = []
    for formation, start, end, old in base.sort("formation_date").select(pl.col("formation_date").dt.date(), pl.col("entry_date").dt.date(), pl.col("exit_date").dt.date(), "return_future_pct").iter_rows():
        new = None if any(start < b <= end for b in breaks) else 100 * (price[end] / price[start] - 1)
        rows.append([formation, start, end, round(old, 4), "" if new is None else round(new, 4), "" if new is None else round(new - old, 4)])
    with open(HERE / "janelas.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([["formation_date", "entry_date", "exit_date", "v17_pct", "b3_pct", "diferenca"], *rows])
    print(len(breaks), "dias ainda sem provento;", len(rows), "janelas;", sum(r[4] != "" for r in rows), "medidas;", [r for r in rows if r[5] != "" and abs(r[5]) > .1])
