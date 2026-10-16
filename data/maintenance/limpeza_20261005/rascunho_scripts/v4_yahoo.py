# -*- coding: utf-8 -*-
"""Fator do Yahoo no dia ex, robusto a descasamento de um dia: compara o retorno ajustado do Yahoo com o bruto da B3
(com provento e razão) em janelas [ex-1, ex], [ex-2, ex+1] e [ex-3, ex+3] pregões; e no nível da janela, v9 - retorno B3 sem direito."""
import math
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
EV = pl.read_parquet(OUT / "v1_eventos.parquet")
W = pl.read_parquet(OUT / "v1_janelas.parquet")
SER = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
syms = sorted(set(W.filter(pl.col("provider_symbol").str.ends_with(".SA"))["b3sym"].to_list()))
S = pl.concat([pl.scan_parquet(f).filter(pl.col("provider_symbol").is_in(syms)).select("provider_symbol", "date", "close", "cash_per_share", "share_ratio").collect()
               for f in SER], how="vertical_relaxed").sort("provider_symbol", "date")
Y = pl.scan_parquet(ROOT / "data/research/precos_yahoo_20261003/precos.parquet").filter(
    pl.col("provider_symbol").is_in([s.replace(".B3", ".SA") for s in syms])).select("provider_symbol", "date", "adjusted_close").collect()
S = S.with_columns(pl.col("provider_symbol").str.replace(r"\.B3$", ".SA").alias("ysym"))
J = S.join(Y.rename({"provider_symbol": "ysym"}), on=["ysym", "date"], how="inner").sort("ysym", "date").with_columns(
    (pl.col("close") * pl.col("share_ratio").fill_null(1.0) / (pl.col("close").shift(1).over("ysym") - pl.col("cash_per_share").fill_null(0.0))).log().alias("lb"),
    (pl.col("adjusted_close") / pl.col("adjusted_close").shift(1).over("ysym")).log().alias("ly"))
J = J.with_columns((pl.col("ly") - pl.col("lb")).alias("d"))
rows = []
for e in EV.filter(pl.col("yahoo_trat").is_not_null()).iter_rows(named=True):
    w = W.filter((pl.col("company_id") == e["company_id"]) & (pl.col("formation_date") == e["formation_date"])).row(0, named=True)
    x = J.filter(pl.col("ysym") == w["provider_symbol"]).with_row_index("i")
    k = x.filter(pl.col("date") == e["data_ex"])
    if k.is_empty():
        continue
    i = k["i"][0]
    def s(a, b):
        z = x.filter((pl.col("i") >= i + a) & (pl.col("i") <= i + b))["d"]
        return float(z.sum()) if z.len() else None
    rows.append({"company_id": e["company_id"], "formation_date": e["formation_date"], "decisao": e["decisao"], "data_ex": e["data_ex"],
                 "lg_1d": s(0, 0), "lg_m1p1": s(-1, 1), "lg_m3p3": s(-3, 3), "e10_trat": e["yahoo_trat"],
                 "v9_menos_b3sem": (w["return_v9"] - w["r_sem"]) if w["return_v9"] is not None else None})
X = pl.DataFrame(rows, infer_schema_length=None).with_columns(
    pl.when(pl.col("lg_m1p1").abs() <= 0.002).then(pl.lit("sem_ajuste")).otherwise(pl.lit("fator")).alias("trat_robusto"))
X.write_parquet(OUT / "v4_yahoo.parquet")
pl.Config.set_tbl_rows(400); pl.Config.set_tbl_width_chars(250)
print(X.filter(pl.col("trat_robusto") != pl.col("e10_trat")).with_columns(pl.col("lg_1d", "lg_m1p1", "lg_m3p3", "v9_menos_b3sem").round(5)))
print(X.group_by("decisao", "e10_trat", "trat_robusto").len().sort("decisao"))
