"""v10f: gravação das partições da reintegração em fatias (pyarrow) — equivalência e memória.

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/reintegracao_limitada.py
1. Equivalência: refaz a reintegração do piloto PIT (16 companhias) com o código atual e compara,
   linha a linha, cada partição, o analytical_long e o analytical_wide com os da reintegração feita
   com o código anterior (write_parquet do Polars).
2. Memória: aplica o contrato e grava a partição da companhia em que a reintegração reapresentada
   foi interrompida (BR_CVM_014826, pico > 14 GB), medindo a memória livre mínima e o pico do processo.
Resultado em reintegracao_limitada.json; saídas temporárias apagadas.
"""
import json
import shutil
import threading
import time
from pathlib import Path

import polars as pl
import psutil

from marketdata.services import reintegrate_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
AUDIT = ROOT / "data/audits/v10f_20261002"
low = {"free": 99.0, "rss": 0.0}


def watch():
    me = psutil.Process()
    while True:
        free, rss = psutil.virtual_memory().available / 1e9, me.memory_info().rss / 1e9
        low["free"], low["rss"] = min(low["free"], free), max(low["rss"], rss)
        if free < 3.0:
            print("vigia: memória livre baixa; interrompendo", flush=True)
            import os
            os._exit(3)
        time.sleep(0.1)


def main():
    out = O / "saida_reintegracao"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    cfg = json.loads((AUDIT / "reintegrar_pit_piloto.json").read_text("utf8"))
    cfg |= {"source_partitions": str(AUDIT / cfg["source_partitions"]), "output": str(out / "piloto"),
            "contract": str((AUDIT / cfg["contract"]).resolve()), "workers": 1}
    (out / "reintegrar.json").write_text(json.dumps(cfg), encoding="utf8")
    reintegrate_panel.reintegrate(out / "reintegrar.json")
    old = AUDIT / "pit_piloto/reintegrado"
    names = sorted(p.name for p in (old / "partitions").glob("*.parquet"))
    result = {"partitions": len(names),
              "partitions_equal": all(pl.read_parquet(old / "partitions" / n).equals(pl.read_parquet(out / "piloto/partitions" / n)) for n in names),
              "long_equal": pl.read_parquet(old / "analytical_long.parquet").equals(pl.read_parquet(out / "piloto/analytical_long.parquet")),
              "wide_equal": pl.read_parquet(old / "analytical_wide.parquet").equals(pl.read_parquet(out / "piloto/analytical_wide.parquet")),
              "bytes_old_mb": round(sum((old / "partitions" / n).stat().st_size for n in names) / 1e6, 1),
              "bytes_new_mb": round(sum((out / "piloto/partitions" / n).stat().st_size for n in names) / 1e6, 1)}
    threading.Thread(target=watch, daemon=True).start()
    source = AUDIT / "restated_completo2/regeneracao/integration_partitions/BR_CVM_014826.parquet"
    contract = json.loads(Path(cfg["contract"]).read_text("utf8"))
    low["free"], low["rss"] = psutil.virtual_memory().available / 1e9, 0.0
    start_free = low["free"]
    t = time.time()
    receipt = reintegrate_panel._one(str(source), str(out / "BR_CVM_014826.parquet"), contract)
    result["largest_restated_partition"] = {"company": "BR_CVM_014826", "rows": receipt["rows"], "seconds": round(time.time() - t),
                                            "free_at_start_gb": round(start_free, 1), "min_free_gb": round(low["free"], 1), "peak_rss_gb": round(low["rss"], 1)}
    result["all_equal"] = result["partitions_equal"] and result["long_equal"] and result["wide_equal"]
    (O / "reintegracao_limitada.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    shutil.rmtree(out)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
