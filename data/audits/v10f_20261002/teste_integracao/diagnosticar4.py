"""v10f: quarta parte do diagnóstico — qual expressão da etapa anterior faz a gravação deixar de fluir.

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar4.py <saida> <variante>
Variantes sobre a etapa basic: rotulos (só literais), renomear (replace_strict com o dicionário real),
concat (concat_str), todas. Saída descartável.
"""
import os
import sys
import threading
import time
from pathlib import Path

import polars as pl
import psutil

RUN = Path.cwd() / "data/audits/v10f_20261002/pit_completo/regeneracao"
low = {"free": 99.0}


def watch():
    while True:
        free = psutil.virtual_memory().available / 1e9
        low["free"] = min(low["free"], free)
        if free < 4.0:
            print(f"vigia: livre {free:.1f} GB; interrompendo", flush=True)
            os._exit(3)
        time.sleep(0.1)


def main():
    out, variant = Path(sys.argv[1]).resolve(), sys.argv[2]
    out.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=watch, daemon=True).start()
    occupied = set(pl.scan_parquet(RUN / "current/full_fundamentals.parquet").select("variable").unique().collect()["variable"])
    old = pl.scan_parquet(RUN / "basic/full_fundamentals.parquet")
    rename = {v: ("round7__" + v if v in occupied else v) for v in old.select("variable").unique().collect()["variable"]}
    exprs = {"rotulos": [pl.lit("round7").alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind")],
             "renomear": [pl.col("variable").alias("original_variable"), pl.col("variable").replace_strict(rename).alias("variable")],
             "concat": [pl.concat_str(pl.lit("round7:"), pl.col("variable")).alias("definition_id")],
             "quando": [pl.when(pl.col("variable").is_in(sorted(k for k, v in rename.items() if v != k))).then(pl.concat_str(pl.lit("round7__"), pl.col("variable"))).otherwise(pl.col("variable")).alias("variable")],
             "copia": [pl.col("variable").alias("original_variable")]}
    chosen = [e for k in ([k for k in exprs if k != "renomear"] if variant == "todas" else [variant]) for e in exprs[k]]
    low["free"] = psutil.virtual_memory().available / 1e9
    t = time.time()
    old.with_columns(chosen).sink_parquet(out / f"{variant}.parquet", compression="zstd", row_group_size=2048, data_page_size=1024 * 1024)
    print(f"{variant}: {time.time() - t:.0f}s, livre mínimo {low['free']:.1f} GB", flush=True)
    (out / f"{variant}.parquet").unlink()


if __name__ == "__main__":
    main()
