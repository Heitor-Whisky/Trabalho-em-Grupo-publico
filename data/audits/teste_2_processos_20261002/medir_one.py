"""Pico do caminho completo da reintegração (_one: contrato + gravação) para uma companhia.
python medir_one.py RUN EMPRESA  (grava numa pasta temporária do teste e apaga em seguida)"""
import json, sys, threading, time
from pathlib import Path
import psutil
from marketdata.services.reintegrate_panel import _one
run, company = sys.argv[1:3]
ROOT = Path.cwd(); AUDIT = ROOT / "data/audits/v10d_20261001"
contract = json.loads((AUDIT / "dependency_contract_v10d.json").read_text("utf8"))
out = Path(__file__).resolve().parent / "tmp_one"; out.mkdir(exist_ok=True)
stage = ["contrato"]; peaks = {}
def sampler():
    p = psutil.Process()
    while True:
        peaks[stage[0]] = max(peaks.get(stage[0], 0), p.memory_info().rss / 1e9); time.sleep(0.05)
threading.Thread(target=sampler, daemon=True).start()
import marketdata.services.reintegrate_panel as rp
original = rp.pl.DataFrame.write_parquet
def tracked(self, *a, **k):
    stage[0] = "gravacao"; return original(self, *a, **k)
rp.pl.DataFrame.write_parquet = tracked
start = time.time()
result = _one(str(AUDIT / run / "regeneracao/integration_partitions" / f"{company}.parquet"), str(out / f"{company}.parquet"), contract)
time.sleep(0.2)
same = result["sha256"] == json.loads((AUDIT / run / "reintegrado/checkpoints.json").read_text("utf8"))["completed"][f"{company}.parquet"]["sha256"]
(out / f"{company}.parquet").unlink(); out.rmdir()
print(json.dumps({"empresa": company, "segundos": round(time.time() - start, 1), "pico_por_etapa_gb": {k: round(v, 2) for k, v in peaks.items()},
                  "peak_wset_gb": round(psutil.Process().memory_info().peak_wset / 1e9, 2), "sha256_igual_v10d": same}, ensure_ascii=False))
