"""v10f: localiza o passo da integração que estoura a memória (diagnóstico; saída descartável).

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar.py <saida>
Repete, passo a passo, as leituras de integrate_analytical sobre os arquivos por etapa da rodada
interrompida e imprime a memória livre mínima de cada passo. Interrompe abaixo de 4 GB livres.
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


def step(label, fn):
    low["free"] = psutil.virtual_memory().available / 1e9
    t = time.time()
    out = fn()
    print(f"{label}: {time.time() - t:.0f}s, livre mínimo {low['free']:.1f} GB", flush=True)
    return out


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True)
    threading.Thread(target=watch, daemon=True).start()
    keys = ["company_id", "reference_date"]
    main_ = pl.scan_parquet(RUN / "current/full_fundamentals.parquet")
    old = pl.scan_parquet(RUN / "basic/full_fundamentals.parquet")
    print("colunas current/basic:", len(main_.collect_schema()), len(old.collect_schema()), flush=True)
    step("chaves current", lambda: main_.select(*keys, "variable").collect())
    step("observações current", lambda: main_.select(keys + ["knowledge_date", "observation_document", "consolidated"]).unique().collect())
    step("sink só current", lambda: main_.sink_parquet(out / "a.parquet", compression="zstd", row_group_size=2048, data_page_size=1024 * 1024))
    step("sink só basic", lambda: old.sink_parquet(out / "b.parquet", compression="zstd", row_group_size=2048, data_page_size=1024 * 1024))
    step("sink concat diagonal_relaxed", lambda: pl.concat([main_, old], how="diagonal_relaxed").sink_parquet(
        out / "c.parquet", compression="zstd", row_group_size=2048, data_page_size=1024 * 1024))


if __name__ == "__main__":
    main()
