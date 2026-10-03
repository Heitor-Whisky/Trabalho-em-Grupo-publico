"""v10f: terceira parte do diagnóstico — a concatenação exatamente como em integrate_analytical.

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar3.py <saida>
Monta os mesmos quadros (rótulo de origem, renomeação das variáveis da etapa anterior) e grava,
medindo a memória livre mínima. Saída descartável.
"""
import os
import sys
import threading
import time
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
RUN = ROOT / "data/audits/v10f_20261002/pit_completo/regeneracao"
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
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True)
    threading.Thread(target=watch, daemon=True).start()
    keys = ["company_id", "reference_date"]
    main_ = pl.scan_parquet(RUN / "current/full_fundamentals.parquet")
    occupied = set(main_.select("variable").unique().collect()["variable"])
    frames = [main_.with_columns(pl.lit("current").alias("integration_source"))]
    label = "round7"
    old = pl.scan_parquet(RUN / "basic/full_fundamentals.parquet")
    oldkeys = old.select(*keys, "variable").collect()
    rename = {v: (label + "__" + v if v in occupied else v) for v in set(oldkeys["variable"])}
    old = old.with_columns(pl.col("variable").alias("original_variable"), pl.col("variable").replace_strict(rename).alias("variable"),
                           pl.lit(label).alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind"),
                           pl.concat_str(pl.lit(label + ":"), pl.col("variable")).alias("definition_id"))
    frames.append(old)
    combined = pl.concat(frames, how="diagonal_relaxed")
    low["free"] = psutil.virtual_memory().available / 1e9
    t = time.time()
    combined.sink_parquet(out / "combined.parquet", compression="zstd", row_group_size=2048, data_page_size=1024 * 1024)
    print(f"sink combinado: {time.time() - t:.0f}s, livre mínimo {low['free']:.1f} GB, threads {pl.thread_pool_size()}", flush=True)


if __name__ == "__main__":
    main()
