"""v10f: segunda parte do diagnóstico de memória da integração (passos depois da concatenação).

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar2.py <pasta do diagnóstico 1>
Sobre c.parquet (concatenação current + basic gerada por diagnosticar.py): leitura filtrada de uma
companhia (como faz a aplicação do contrato), e a leitura das colunas de valor usada no formato largo.
"""
import os
import sys
import threading
import time
from pathlib import Path

import polars as pl
import psutil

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
    print(f"{label}: {time.time() - t:.1f}s, livre mínimo {low['free']:.1f} GB", flush=True)
    return out


def main():
    folder = Path(sys.argv[1]).resolve()
    threading.Thread(target=watch, daemon=True).start()
    c = folder / "c.parquet"
    companies = pl.scan_parquet(c).select("company_id").unique().collect()["company_id"].sort().to_list()
    for company in [companies[0], "BR_CVM_009512", companies[-1]]:
        part = step(f"companhia {company}", lambda: pl.scan_parquet(c).filter(pl.col("company_id") == company).collect())
        print("  linhas", part.height, "MB", round(part.estimated_size() / 1e6), flush=True)
        del part
    step("valores (formato largo)", lambda: pl.read_parquet(c, columns=["company_id", "reference_date", "variable", "value"]))


if __name__ == "__main__":
    main()
