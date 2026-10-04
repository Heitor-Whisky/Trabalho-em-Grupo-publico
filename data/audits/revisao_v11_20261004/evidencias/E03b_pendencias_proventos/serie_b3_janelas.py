"""E03b: retorno da série B3 oficial em cada janela pendente, com a convenção da formação (somente leitura fora desta pasta).

Séries: data/research/serie_b3_20261002/series_b3.parquet e serie_b3_recuperadas_20261003/series_b3.parquet, preenchidas no
calendário da formação v9 por marketdata.services.b3_total_return.fill_calendar (outside="drop": dia sem negócio repete o
fechamento com volume 0), exatamente como data/audits/revisao_v9_20261003/retornos/diagnosticar.py (main + compare).
A janela só é comparável com preço positivo nas duas pontas e o mesmo segmento de ajuste.

Também grava, para cada janela, os pregões da série em [entrada, saída] (fechamento bruto, fator de cotação, volume, marcas,
distribuição, proventos e razão de ações da B3, segmento) em tmp/serie_janelas.parquet, usados pela decisão e pela
autoconferência.

Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/serie_b3_janelas.py
"""
import sys
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
RAIZ = Path.cwd()
sys.path.insert(0, str(RAIZ / "data/audits/revisao_v9_20261003"))
sys.path.insert(0, str(RAIZ / "data/audits/revisao_v9_20261003/retornos"))
from comum import calendar, series, windows  # noqa: E402
from marketdata.services.b3_total_return import fill_calendar  # noqa: E402

KEY = ["company_id", "formation_date"]


def main():
    alvos = pl.read_csv(PASTA / "alvos.csv", infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date())
    cal = calendar()
    w = windows().join(alvos.select(KEY), on=KEY, how="inner")
    assert w.height == alvos.height, (w.height, alvos.height)
    symbols = w["b3_symbol"].unique().to_list()
    bars = series(symbols)
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "volume", "adjustment_segment", "price_source"), cal,
                         outside="drop")
    # compare() de diagnosticar.py, sem importar o módulo (ele importa insumos pesados no topo).
    ends = grid.select("provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment")
    for end in ["entry", "exit"]:
        w = w.join(ends.rename({"provider_symbol": "b3_symbol", "date": end, "adjusted_close": f"b3_{end}_adjusted", "volume": f"b3_{end}_volume",
                                "adjustment_segment": f"b3_{end}_segment"}), on=["b3_symbol", end], how="left")
    have = grid["provider_symbol"].unique().to_list()
    situation = (pl.when(~pl.col("b3_symbol").is_in(have)).then(pl.lit("sem_serie"))
                 .when(~((pl.col("b3_entry_adjusted") > 0) & (pl.col("b3_exit_adjusted") > 0)).fill_null(False)).then(pl.lit("sem_preco_na_ponta"))
                 .when(pl.col("b3_entry_segment") != pl.col("b3_exit_segment")).then(pl.lit("quebra"))
                 .otherwise(pl.lit("comparavel")))
    w = w.with_columns(situation.alias("situacao_b3")).with_columns(
        pl.when(pl.col("situacao_b3") == "comparavel").then(pl.col("b3_exit_adjusted") / pl.col("b3_entry_adjusted") - 1).alias("b3_return"))
    w = w.with_columns(((pl.col("b3_return") - pl.col("return_yahoo_adj")) * 100).alias("diff_pp"))
    w.write_parquet(PASTA / "tmp/serie_b3_janelas.parquet")
    w.write_csv(PASTA / "tmp/serie_b3_janelas.csv")
    # Pregões da série em cada janela.
    partes = []
    for r in w.iter_rows(named=True):
        b = bars.filter((pl.col("provider_symbol") == r["b3_symbol"]) & pl.col("date").is_between(r["entry"], r["exit"]))
        partes.append(b.select("provider_symbol", "date", "source_ticker", "close", "close_raw", "quote_factor", "volume", "share_spec", "bdi_code",
                               "dist_number", "ex_marks", "distribution_changed", "cash_per_share", "share_ratio", "events", "break_reason",
                               "adjustment_segment", "adjusted_close", "prev_close").with_columns(
            pl.lit(r["company_id"]).alias("company_id"), pl.lit(r["formation_date"]).alias("formation_date")))
    pl.concat(partes).write_parquet(PASTA / "tmp/serie_janelas.parquet")
    with pl.Config(tbl_rows=60, tbl_cols=20, tbl_width_chars=250):
        print(w.select("ticker", "formation_date", "entry", "exit", "return_yahoo_adj", "b3_return", "diff_pp", "situacao_b3", "b3_entry_segment",
                       "b3_exit_segment", "b3_entry_volume", "b3_exit_volume").sort("formation_date", "ticker"))


if __name__ == "__main__":
    main()
