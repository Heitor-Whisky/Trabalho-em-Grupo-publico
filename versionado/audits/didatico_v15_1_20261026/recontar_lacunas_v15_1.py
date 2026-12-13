"""Recontagem das lacunas internas (sandwich gaps) da v14.1, da v15 e da v15.1, nas três camadas da auditoria que motivou o plano v15
(as funções de data/audits/didatico_v15_20261025/recontar_lacunas_v15.py, sem mudança de critério).

Executar da raiz: python data/audits/didatico_v15_1_20261026/recontar_lacunas_v15_1.py
Saídas nesta pasta: recontagem_camada_{1,2,3}_v15_1.csv (uma coluna por versão e as diferenças v15.1 - v15 e v15.1 - v14.1).
"""
import importlib.util
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("recontar_v15", ROOT / "data/audits/didatico_v15_20261025/recontar_lacunas_v15.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
RUNS = {"v14_1": ("data/exports/mestrado_didatico_v14_1_20261019", "data/audits/v14_1_20261019/pit/lacunas_final/celulas.parquet"),
        "v15": ("data/exports/mestrado_didatico_v15_20261025", "data/audits/v15_20261024/pit/lacunas_final/celulas.parquet"),
        "v15_1": ("data/exports/mestrado_didatico_v15_1_20261026", "data/audits/v15_1_20261026/pit/lacunas_final/celulas.parquet")}


def main():
    layers = {1: ("primary_cause", R.accounting, 1), 2: ("variavel", R.market, 0), 3: ("primary_exclusion", R.intermediate, 0)}
    for n, (key, fn, which) in layers.items():
        t = None
        for tag, paths in RUNS.items():
            f = fn(paths[which]).rename({"len": tag})
            t = f if t is None else t.join(f, on=key, how="full", coalesce=True)
        t = t.fill_null(0).with_columns((pl.col("v15_1").cast(pl.Int64) - pl.col("v15").cast(pl.Int64)).alias("v15_1_menos_v15"),
                                        (pl.col("v15_1").cast(pl.Int64) - pl.col("v14_1").cast(pl.Int64)).alias("v15_1_menos_v14_1")).sort("v15_1", descending=True)
        t.write_csv(O / f"recontagem_camada_{n}_v15_1.csv")
        print(f"camada {n}: v14.1 {t['v14_1'].sum()} → v15 {t['v15'].sum()} → v15.1 {t['v15_1'].sum()}")


if __name__ == "__main__":
    main()
