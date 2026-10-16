"""Pico de memória do contrato numa partição: python medir_pico.py {novo,antigo} RUN EMPRESA"""
import json, sys, time
from pathlib import Path
import polars as pl, psutil
from marketdata.services.analytical_contract import _apply_contract_whole, apply_contract

mode, run, company = sys.argv[1:4]
AUDIT = Path.cwd() / "data/audits/v10d_20261001"
contract = json.loads((AUDIT / "dependency_contract_v10d.json").read_text("utf8"))
base = psutil.Process().memory_info().rss / 1e9
start = time.time()
function = apply_contract if mode == "novo" else _apply_contract_whole
out, changes = function(pl.read_parquet(AUDIT / run / "regeneracao/integration_partitions" / f"{company}.parquet"), contract)
print(json.dumps({"modo": mode, "run": run, "empresa": company, "linhas": out.height, "segundos": round(time.time() - start, 1),
                  "rss_inicial_gb": round(base, 2), "pico_gb": round(psutil.Process().memory_info().peak_wset / 1e9, 2),
                  "saida_estimada_gb": round(out.estimated_size() / 1e9, 2)}, ensure_ascii=False))
