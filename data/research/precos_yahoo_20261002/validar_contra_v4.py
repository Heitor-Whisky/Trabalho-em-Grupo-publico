"""Confere a nova série do Yahoo contra os retornos já usados na base didática v4.

Executar da raiz: python data/research/precos_yahoo_20261002/validar_contra_v4.py
Para cada uma das 5.336 observações da v4 recalcula o retorno (ajustado de saída / ajustado de
entrada − 1) nas mesmas datas de entrada e saída com a série nova e compara com return_raw.
Compara razões, não níveis: o Yahoo reajusta os níveis a cada provento posterior à coleta.
Também confere que as datas de entrada e saída da v4 estão no calendário derivado da série.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import market_calendar

O = Path(__file__).resolve().parent
ROOT = Path.cwd()


def main():
    v4 = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v4_sobre_v10d_20261002/base_principal.parquet",
                         columns=["estimation_id", "provider_symbol", "entry_date", "exit_date", "return_raw"]).with_columns(
        pl.col("entry_date").cast(pl.Date), pl.col("exit_date").cast(pl.Date))
    prices = pl.read_parquet(O / "precos.parquet").select("provider_symbol", "date", "adjusted_close", "volume")
    x = v4.join(prices.rename({"date": "entry_date", "adjusted_close": "entry_new", "volume": "entry_volume"}), on=["provider_symbol", "entry_date"], how="left")
    x = x.join(prices.rename({"date": "exit_date", "adjusted_close": "exit_new", "volume": "exit_volume"}), on=["provider_symbol", "exit_date"], how="left")
    x = x.with_columns((pl.col("exit_new") / pl.col("entry_new") - 1).alias("return_new")).with_columns(
        (pl.col("return_new") - pl.col("return_raw")).abs().alias("dif"))
    calendar = market_calendar(prices, 20)
    days = set(calendar["date"].to_list())
    summary = {"observacoes_v4": v4.height, "com_barra_nos_dois_extremos": int(x["return_new"].is_not_null().sum()),
               "dif_max": float(x["dif"].max()), "dif_acima_1e-6": int((x["dif"] > 1e-6).sum()),
               "dif_acima_1e-3": int((x["dif"] > 1e-3).sum()),
               "volume_zero_em_extremo": int(((x["entry_volume"] == 0) | (x["exit_volume"] == 0)).sum()),
               "datas_entrada_fora_do_calendario": int((~x["entry_date"].is_in(days)).sum()),
               "datas_saida_fora_do_calendario": int((~x["exit_date"].is_in(days)).sum()),
               "calendario_dias": calendar.height}
    x.filter(pl.col("dif") > 1e-6).write_csv(O / "validacao_v4_divergencias.csv")
    (O / "validacao_v4.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
