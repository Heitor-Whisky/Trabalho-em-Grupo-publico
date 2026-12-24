"""As janelas da v17 com retorno e sem linha nos alertas: a linha que cada uma ganha na base nova (``cadeia_base.retornos.complete_alerts``), e o controle da
regra nas janelas que já tinham linha.

    PYTHONPATH=. python versionado/audits/janelas_sem_rotulo_20261224/medir.py <series_b3.parquet>

Só lê a base publicada da v17. As correções são as que ``configurar-retornos`` daria a estas janelas: B3 onde a série é completa e a tabela dos direitos."""
import sys
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.retornos import complete_alerts
from marketdata.services.return_rules import b3_window_corrections, rights_corrections
from marketdata.utils.identifiers import b3_symbol_expr
from marketdata.utils.paths import localizar

FOLDER = Path(__file__).resolve().parent
KEY = ["company_id", "formation_date"]
FLAGS = ["restituicao_capital_na_janela", "marca_x_sem_fator_na_janela", "situacao_especial_na_janela", "bdi58_na_janela"]


def main(series: str) -> None:
    base = pl.read_parquet(localizar("data/exports/mestrado_didatico_v17_20261030/base_principal.parquet")).filter(pl.col("return_future_pct").is_not_null())
    w = base.select("company_id", pl.col("formation_date").cast(pl.Date), "provider_symbol", pl.col("entry_date").cast(pl.Date).alias("entry"),
                    pl.col("exit_date").cast(pl.Date).alias("exit"), (pl.col("return_future_pct") / 100).alias("return_yahoo_adj"), "return_cross_check", *FLAGS)
    bare = w.filter(pl.col("return_cross_check").is_null())
    alerts = w.filter(pl.col("return_cross_check").is_not_null()).select(*KEY, "return_cross_check", *FLAGS)
    names = bare.with_columns(pl.coalesce(b3_symbol_expr(), "provider_symbol").alias("_b3"))["_b3"].unique().to_list()
    bars = pl.scan_parquet(series).filter(pl.col("provider_symbol").is_in(names)).collect()
    rights = pl.read_csv(localizar("versionado/live/direitos_subscricao/direitos_subscricao.csv"), infer_schema=False).with_columns(pl.col("formation_date").str.to_date())
    rights = rights.join(bare.select(KEY), on=KEY, how="semi")
    own = rights_corrections(rights, bare, bars)
    moved, _ = b3_window_corrections(bare.join(rights.select(KEY), on=KEY, how="anti"), bars)
    corrections = pl.concat([own, moved], how="diagonal_relaxed")
    gone = corrections.filter(pl.col("correction_type") == "suspend").select(KEY)
    _, rows = complete_alerts(alerts, bare.join(gone, on=KEY, how="anti"), corrections, [series])
    out = bare.select(*KEY, "provider_symbol", "entry", "exit").join(corrections.select(*KEY, "correction_type"), on=KEY, how="left").join(rows, on=KEY, how="left").sort(KEY)
    out = out.with_columns(pl.any_horizontal(FLAGS).fill_null(False).alias("alerta_por_evento"))
    out.write_csv(FOLDER / "janelas.csv")
    print(out.height, out.group_by("return_cross_check").len().sort("len").rows(), "com alerta", out["alerta_por_evento"].sum(), out.select(pl.col(FLAGS).sum()).to_dicts())
    # controle: a mesma regra nas janelas que já tinham linha tem de devolver as marcas que elas têm
    empty = alerts.clear()
    none = corrections.clear()
    _, again = complete_alerts(empty, w.filter(pl.col("return_cross_check").is_not_null()), none, [series])
    j = alerts.join(again, on=KEY, suffix="_regra")
    away = pl.concat([j.filter(pl.col(n) != pl.col(n + "_regra")).select(*KEY, pl.lit(n).alias("coluna"), pl.col(n).alias("na_v17"), pl.col(n + "_regra").alias("pela_regra")) for n in FLAGS])
    away.sort(KEY).write_csv(FOLDER / "controle_divergencias.csv")
    print("controle", j.height, away.rows())


if __name__ == "__main__":
    main(sys.argv[1])
