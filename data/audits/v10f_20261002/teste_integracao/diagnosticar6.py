"""v10f: sexta parte do diagnóstico — renomear sem sobrescrever a coluna lida (nova coluna, depois troca).

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar6.py <saida> <threads-info>
Compara, na etapa basic, a gravação com a coluna variable sobrescrita e com uma coluna nova trocada no fim,
e confere que o conteúdo é igual. Saída descartável.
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
W = dict(compression="zstd", row_group_size=2048, data_page_size=1024 * 1024)


def watch():
    while True:
        free = psutil.virtual_memory().available / 1e9
        low["free"] = min(low["free"], free)
        if free < 4.0:
            print(f"vigia: livre {free:.1f} GB; interrompendo", flush=True)
            os._exit(3)
        time.sleep(0.1)


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=watch, daemon=True).start()
    occupied = set(pl.scan_parquet(RUN / "current/full_fundamentals.parquet").select("variable").unique().collect()["variable"])
    old = pl.scan_parquet(RUN / "basic/full_fundamentals.parquet")
    collide = sorted(v for v in old.select("variable").unique().collect()["variable"] if v in occupied)
    renamed = pl.when(pl.col("variable").is_in(collide)).then(pl.concat_str(pl.lit("round7__"), pl.col("variable"))).otherwise(pl.col("variable"))
    columns = old.collect_schema().names()
    frame = (old.with_columns(pl.col("variable").alias("original_variable"), renamed.alias("_renamed"),
                              pl.lit("round7").alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind"),
                              pl.concat_str(pl.lit("round7:"), pl.col("variable")).alias("definition_id"))
             .select([pl.col("_renamed").alias("variable") if c == "variable" else pl.col(c) for c in columns]
                     + ["original_variable", "integration_source", "definition_kind", "definition_id"]))
    low["free"] = psutil.virtual_memory().available / 1e9
    t = time.time()
    frame.sink_parquet(out / "nova.parquet", **W)
    print(f"nova coluna: {time.time() - t:.0f}s, livre mínimo {low['free']:.1f} GB", flush=True)
    a = pl.scan_parquet(out / "nova.parquet").select("variable", "original_variable", "definition_id").collect()
    b = old.select(renamed.alias("variable"), pl.col("variable").alias("original_variable"), pl.concat_str(pl.lit("round7:"), pl.col("variable")).alias("definition_id")).collect()
    print("mesmo conteúdo:", a.equals(b), "colunas:", pl.scan_parquet(out / "nova.parquet").collect_schema().names()[:6], flush=True)
    (out / "nova.parquet").unlink()


if __name__ == "__main__":
    main()
