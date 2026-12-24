"""python comparar.py <pasta das rodadas> [...]: grava celulas.csv com cada célula que muda entre a chave sem (L) e com (N) `lines_only_before`.

Cada pasta tem {L,N}_{pit,restated}/reg/analytical_long.parquet, as saídas de ../chaves_balanco_nuvem_20261224/rodar.py: L com o código e o
dicionário do PR 177, N com os deste. A D&A da DVA da mesma célula vai ao lado da D&A da DFC."""
import sys
from pathlib import Path

import polars as pl

c, K = pl.col, ["company_id", "reference_date", "variable"]


def celulas(caminho):
    return pl.scan_parquet(caminho).select("company_id", c("reference_date").cast(pl.String), "variable", c("value").cast(pl.Float64), causa=c("reasons").cast(pl.List(pl.String)).list.sort().list.join("; "))


def diferencas(pasta, visao):
    sem, com = (pasta / f"{estado}_{visao}/reg/analytical_long.parquet" for estado in "LN")
    if not (sem.exists() and com.exists()):
        return None
    dva = celulas(com).filter(c("variable").str.starts_with("dda_dva_")).select("company_id", "reference_date", c("variable").str.replace("dda_dva", "dda_dfc_candidate"), dva=c("value"))
    lado = celulas(sem).join(celulas(com), on=K, how="full", coalesce=True, suffix="_n").filter(~c("value").eq_missing(c("value_n")))
    return lado.join(dva, on=K, how="left").select(pl.lit(visao).alias("visao"), *K, antes="value", depois="value_n", dva="dva", causa_antes="causa", causa_depois="causa_n").collect(engine="streaming")


if __name__ == "__main__":
    partes = [d for pasta in sys.argv[1:] for visao in ("pit", "restated") if (d := diferencas(Path(pasta), visao)) is not None]
    t = pl.concat(partes).unique(["visao", *K]).sort("visao", *K)
    t.write_csv(Path(__file__).with_name("celulas.csv"))
    print(t.height, "células")
