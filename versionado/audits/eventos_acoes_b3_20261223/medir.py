"""Efeito de ``eventos.csv`` nas séries canônicas e nas janelas da base da v17. Não muda nada: só mede.

    python versionado/audits/eventos_acoes_b3_20261223/medir.py <pasta das séries canônicas>

1. liga os eventos às barras com o código da rodada (``documented_records``, ``stock_events``, ``bind_events``) e confere que cada um cai no dia da marca, uma vez por símbolo, e só onde
   a série quebrava;
2. refaz o retorno das janelas da base que passam por um deles e deixa em ``janelas.csv`` a diferença para o retorno gravado na v17."""
import math
import sys
from pathlib import Path

import polars as pl

from marketdata.live.market import documented_records
from marketdata.services.b3_total_return import BREAK_MARKS, bind_events, cash_events, stock_events

HERE = Path(__file__).resolve().parent
BASE = Path("versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet")
NO_CASH = [{"company_id": "", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": "01/01/2000", "valueCash": "1", "quotedPerShares": "1", "dateApproval": "01/01/2000"}]  # só o formato


def with_events(series, events_csv=HERE / "eventos.csv"):
    """A série com o ln do retorno diário depois dos eventos novos (``ln``), se ela ainda quebra no dia (``broken``) e se o evento é novo (``new``)."""
    cash, stock = documented_records(events_csv, series)
    bound = bind_events(series.select("provider_symbol", "date", "close", "company_id", "share_type", "isin"), cash_events(cash or NO_CASH).head(len(cash)), stock_events(stock))
    assert bound.select("provider_symbol", "bar", "kind").is_unique().all()
    bound = bound.group_by("provider_symbol", "date").agg(pl.col("share_ratio").filter(pl.col("kind") == "stock").first().alias("ratio"),
                                                          pl.col("value_per_share").filter(pl.col("kind") == "cash").sum().alias("new_cash"))
    s = series.sort("provider_symbol", "date").join(bound, on=["provider_symbol", "date"], how="left").sort("provider_symbol", "date")
    wrong = s.filter(pl.col("ratio").is_not_null() & (pl.col("break_reason").fill_null("") != "unrecorded_stock_event"))
    assert wrong.is_empty(), wrong.select("provider_symbol", "date", "ratio", "break_reason")
    before = pl.col("close").shift(1).over("provider_symbol")
    return s.with_columns(pl.when(pl.col("ratio").is_not_null()).then(((pl.col("close") * pl.col("ratio") + pl.col("cash_per_share").fill_null(0) + pl.col("new_cash")) / before).log()).otherwise(pl.col("log_gross")).alias("ln"),
                          (pl.col("break_reason").is_not_null() & (pl.col("ratio").is_null() | pl.col("ex_marks").str.contains(f"[{BREAK_MARKS}]"))).alias("broken"), pl.col("ratio").is_not_null().alias("new"))


def windows(series):
    base = pl.read_parquet(BASE).select("company_id", "ticker", *[pl.col(c).cast(pl.Date) for c in ("formation_date", "entry_date", "exit_date")], "price_source", "return_future_pct")
    bars = {k[0]: v for k, v in series.group_by("provider_symbol")}
    rows = []
    for r in base.iter_rows(named=True):
        s = bars.get(r["ticker"] + ".B3")
        if s is None:
            continue
        inside = s.filter((pl.col("date") > r["entry_date"]) & (pl.col("date") <= r["exit_date"]))
        if not inside["new"].any():
            continue
        whole = r["entry_date"] in s["date"] and r["exit_date"] in s["date"] and not inside["broken"].any()
        value = 100 * (math.exp(inside["ln"].sum()) - 1) if whole else None
        rows.append({**r, "return_b3_pct": value, "difference": None if value is None else value - r["return_future_pct"], "ex_dates": ";".join(map(str, inside.filter("new")["date"]))})
    return pl.DataFrame(rows, infer_schema_length=None).sort(pl.col("difference").abs(), descending=True, nulls_last=True)


if __name__ == "__main__":
    s = with_events(pl.read_parquet(Path(sys.argv[1]) / "series_b3.parquet"))
    w = windows(s)
    w.with_columns(pl.col("return_future_pct", "return_b3_pct", "difference").round(4)).write_csv(HERE / "janelas.csv")
    left = s.filter("broken").group_by("break_reason").len()
    print({"dias com evento": int(s["new"].sum()), "ainda quebrados pela marca de direito": s.filter(pl.col("new") & pl.col("broken")).height, "quebras que ficam": dict(left.iter_rows()), "janelas": w.height, "comparáveis": w["difference"].is_not_null().sum(),
           "acima de 0,1 ponto": int((w["difference"].abs() > .1).sum()), "acima de 1 ponto": int((w["difference"].abs() > 1).sum())})
