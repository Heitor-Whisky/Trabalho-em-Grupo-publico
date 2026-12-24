"""Mede na v17 a regra "B3 sempre que a série for completa" (24/12/2026): quantas janelas do Yahoo passam à B3 e quanto o retorno muda.

Uso: python medir.py <series_b3.parquet>. Grava faixas.csv, maiores.csv (as que mudam mais de 1 ponto) e sem_serie_completa.csv ao lado."""
import math
import sys
from pathlib import Path

import polars as pl

from marketdata.services.return_rules import KEY, b3_window_corrections, b3_window_states

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "exports/mestrado_didatico_v17_20261030/base_principal.parquet"
BANDS = [(0.01, "até 0,01"), (0.1, "0,01 a 0,1"), (1.0, "0,1 a 1"), (math.inf, "mais de 1")]


def main(series: str) -> None:
    day = lambda n: pl.col(n).cast(pl.String).str.slice(0, 10).str.to_date()
    w = pl.read_parquet(BASE).filter(pl.col("price_source") == "yahoo_chart_adjusted_close").select(
        "ticker", "company_id", day("formation_date").alias("formation_date"), "provider_symbol", day("entry_date").alias("entry"), day("exit_date").alias("exit"),
        (pl.col("return_future_pct") / 100).alias("return_yahoo_adj"))
    bars = pl.read_parquet(series)
    moved, kept = b3_window_corrections(w, bars)
    states = b3_window_states(w.drop("ticker"), bars)
    d = moved.join(w.select("ticker", *KEY, "return_yahoo_adj"), on=KEY).with_columns(
        (100 * (pl.col("return") - pl.col("return_yahoo_adj"))).alias("dif"), ((1 + pl.col("return")) / (1 + pl.col("return_yahoo_adj"))).log().abs().alias("_k"))
    rows, low = [], 0.0
    for high, name in BANDS:
        x = d.filter((pl.col("dif").abs() <= high) & ((pl.col("dif").abs() > low) if low else pl.lit(True)))
        rows.append(dict(diferenca_em_pontos=name, janelas=x.height, b3_maior=x.filter(pl.col("dif") > 0).height, b3_menor=x.filter(pl.col("dif") < 0).height))
        low = high
    pl.DataFrame(rows).write_csv(HERE / "faixas.csv")
    pct = lambda n: (100 * pl.col(n)).round(4)
    d.filter(pl.col("dif").abs() > 1).sort(pl.col("dif").abs(), descending=True).select("ticker", *KEY, "entry", "exit", pct("return_yahoo_adj").alias("yahoo_pct"), pct("return").alias("b3_pct"),
                                                                                    pl.col("dif").round(4).alias("diferenca")).write_csv(HERE / "maiores.csv")
    states.filter(pl.col("situacao_b3").is_not_null()).join(w.select("ticker", *KEY), on=KEY).sort(KEY).select("ticker", *KEY, "entry", "exit", "situacao_b3").write_csv(HERE / "sem_serie_completa.csv")
    print({"janelas do Yahoo": w.height, "passam à B3": moved.height, "ficam no Yahoo": w.height - moved.height, "ficam com a marca": kept.height, "mudam momento e betas (|ln k| > 0,01)": d.filter(pl.col("_k") > 0.01).height,
           "diferença média em pontos": round(d["dif"].mean(), 4), "mediana do valor absoluto": round(d["dif"].abs().median(), 6)})
    print(rows)
    print(dict(states.filter(pl.col("situacao_b3").is_not_null()).group_by("situacao_b3").len().iter_rows()))


if __name__ == "__main__":
    main(sys.argv[1])
