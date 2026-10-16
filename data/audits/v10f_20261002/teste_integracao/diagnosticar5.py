"""v10f: quinta parte do diagnóstico — a integração inteira (código atual), passo a passo.

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/diagnosticar5.py <saida>
Repete o corpo de integrate_analytical (concatenação, contrato por companhia, concatenação das
partições, formato largo) imprimindo a memória livre mínima de cada passo. Saída descartável.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import polars as pl
import psutil

from marketdata.services.analytical_contract import apply_contract

ROOT = Path.cwd()
RUN = ROOT / "data/audits/v10f_20261002/pit_completo/regeneracao"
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


def step(label, fn):
    low["free"] = psutil.virtual_memory().available / 1e9
    t = time.time()
    out = fn()
    print(f"{label}: {time.time() - t:.0f}s, livre mínimo {low['free']:.1f} GB", flush=True)
    return out


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True)
    threading.Thread(target=watch, daemon=True).start()
    contract = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_completo.json").read_text("utf8"))["integration"]["dependency_contract"]
    keys = ["company_id", "reference_date"]
    main_ = pl.scan_parquet(RUN / "current/full_fundamentals.parquet")
    occupied = set(main_.select("variable").unique().collect()["variable"])
    old = pl.scan_parquet(RUN / "basic/full_fundamentals.parquet")
    names = set(old.select("variable").unique().collect()["variable"])
    collide = sorted(v for v in names if v in occupied)
    old = old.with_columns(pl.col("variable").alias("original_variable"),
                           pl.when(pl.col("variable").is_in(collide)).then(pl.concat_str(pl.lit("round7__"), pl.col("variable"))).otherwise(pl.col("variable")).alias("variable"),
                           pl.lit("round7").alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind"),
                           pl.concat_str(pl.lit("round7:"), pl.col("variable")).alias("definition_id"))
    combined = pl.concat([main_.with_columns(pl.lit("current").alias("integration_source")), old], how="diagonal_relaxed")
    long = out / "analytical_long.parquet"
    step("concatenação", lambda: combined.sink_parquet(long, **W))
    companies = pl.scan_parquet(long).select("company_id").unique().collect()["company_id"].sort().to_list()
    parts = out / "partitions"; parts.mkdir()

    def contract_loop():
        worst = 99.0
        for n, company in enumerate(companies, 1):
            part, _ = apply_contract(pl.scan_parquet(long).filter(pl.col("company_id") == company).collect(), contract)
            part.write_parquet(parts / f"{company}.parquet", **W)
            worst = min(worst, low["free"])
            if n % 50 == 0:
                print(f"  contrato {n}/{len(companies)}: livre mínimo até aqui {worst:.1f} GB", flush=True)
    step("contrato por companhia", contract_loop)
    step("concatenação das partições", lambda: pl.concat([pl.scan_parquet(p) for p in sorted(parts.glob("*.parquet"))], how="diagonal_relaxed")
         .sink_parquet(out / "long2.parquet", **W))
    values = step("valores", lambda: pl.read_parquet(out / "long2.parquet", columns=keys + ["variable", "value"]))
    step("pivot", lambda: values.pivot(on="variable", index=keys, values="value"))


if __name__ == "__main__":
    main()
