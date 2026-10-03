"""v10f: mede o pico de memória da integração (integrate_analytical) com poucas threads do Polars.

Executar da raiz, com POLARS_MAX_THREADS definido: python data/audits/v10f_20261002/teste_integracao/medir.py <saida>
Usa os arquivos por etapa (full_fundamentals.parquet) da rodada PIT interrompida em 02/10/2026 17:03
pelo vigia de memória na integração. Só mede: a saída é descartável e não substitui nenhuma rodada.
Interrompe tudo se a memória livre cair abaixo de 4 GB.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import polars as pl
import psutil

from marketdata.services.analytical_export import integrate_analytical

ROOT = Path.cwd()
RUN = ROOT / "data/audits/v10f_20261002/pit_completo/regeneracao"
FLOOR = 4.0
low = {"free": psutil.virtual_memory().available / 1e9, "rss": 0.0}


def watch():
    me = psutil.Process()
    while True:
        free, rss = psutil.virtual_memory().available / 1e9, me.memory_info().rss / 1e9
        low["free"], low["rss"] = min(low["free"], free), max(low["rss"], rss)
        if free < FLOOR:
            print(f"vigia: livre {free:.1f} GB < {FLOOR} GB; interrompendo", flush=True)
            os._exit(3)
        time.sleep(0.2)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True)
    run = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_completo.json").read_text("utf8"))
    start_free = psutil.virtual_memory().available / 1e9
    threading.Thread(target=watch, daemon=True).start()
    t = time.time()
    result = integrate_analytical(RUN / "current/full_fundamentals.parquet", {"round7": RUN / "basic/full_fundamentals.parquet"},
                                  out / "analytical_long.parquet", out / "analytical_wide.parquet", run["integration"]["dependency_contract"])
    report = {"polars_threads": pl.thread_pool_size(), "free_at_start_gb": round(start_free, 1), "min_free_gb": round(low["free"], 1),
              "peak_rss_gb": round(low["rss"], 1), "seconds": round(time.time() - t), "observations": result["observations"], "rows": result["rows"]}
    (out / "medicao.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
