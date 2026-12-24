"""Confere cada linha de eventos.csv na série canônica da B3: o evento cai num pregão em que o número de distribuição mudou e que não tem evento gravado, e
o retorno do dia deixa de ter o salto da mudança de quantidade.

    python versionado/audits/distribuicao_sem_marca_20261224/conferir.py <series_b3.parquet> [saida.csv]

A série é a de antes das linhas (``scripts/montar_series_canonicas.py``); com a refeita, a conferência recusa, porque o evento já está lá."""
import sys
from pathlib import Path

import polars as pl

FOLDER = Path(__file__).resolve().parent


def ratio(action: str, value: float) -> float:
    """Ações novas por antiga."""
    return value if action == "GRUPAMENTO" else 1 + value / 100


def check(events: pl.DataFrame, series: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for e in events.iter_rows(named=True):
        bars = series.filter(pl.col("provider_symbol") == e["provider_symbol"]).sort("date").with_row_index("_i")
        after = bars.filter(pl.col("date").cast(pl.String) > e["com_date"]).row(0, named=True)
        before = bars.row(after["_i"] - 1, named=True)
        if after["events"] or after["break_reason"] or after["dist_number"] == before["dist_number"]:
            raise SystemExit(f"{e['provider_symbol']} {after['date']}: já tem evento ou quebra, ou o número de distribuição não mudou")
        k = ratio(e["action"], float(e["value"]))
        change = after["close_raw"] / before["close_raw"]
        rows.append(dict(provider_symbol=e["provider_symbol"], com_date=e["com_date"], action=e["action"], novas_por_antiga=k, pregao_anterior=before["date"], pregao=after["date"],
                         fechamento_anterior=before["close_raw"], fechamento=after["close_raw"], dist_anterior=before["dist_number"], dist=after["dist_number"],
                         retorno_sem_evento_pct=round(100 * (change - 1), 4), retorno_com_evento_pct=round(100 * (change * k - 1), 4)))
    return pl.DataFrame(rows)


if __name__ == "__main__":
    table = check(pl.read_csv(FOLDER / "eventos.csv", infer_schema=False), pl.read_parquet(sys.argv[1]))
    table.write_csv(sys.argv[2] if len(sys.argv) > 2 else FOLDER / "conferencia.csv")
    with pl.Config(tbl_rows=-1, tbl_cols=-1, tbl_width_chars=250):
        print(table)
