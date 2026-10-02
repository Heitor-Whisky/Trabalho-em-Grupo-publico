"""Pico e sha256 da gravação da partição sob variantes: python variantes_gravacao.py VARIANTE RUN EMPRESA
VARIANTE: novo | novo_rechunk | antigo | novo_sink | antigo_manter (grava e mantém o arquivo)"""
import json, sys, threading, time, hashlib
from pathlib import Path
import polars as pl, psutil
from marketdata.services.analytical_contract import apply_contract, _apply_contract_whole
variant, run, company = sys.argv[1:4]
AUDIT = Path.cwd() / "data/audits/v10d_20261001"
contract = json.loads((AUDIT / "dependency_contract_v10d.json").read_text("utf8"))
peaks, stage = {}, ["contrato"]
def sampler():
    p = psutil.Process()
    while True:
        peaks[stage[0]] = max(peaks.get(stage[0], 0), p.memory_info().rss / 1e9); time.sleep(0.05)
threading.Thread(target=sampler, daemon=True).start()
src = AUDIT / run / "regeneracao/integration_partitions" / f"{company}.parquet"
result, _ = (_apply_contract_whole if variant.startswith("antigo") else apply_contract)(pl.read_parquet(src), contract)
chunks = result.n_chunks("all") if hasattr(result, "n_chunks") else None
if variant == "novo_rechunk":
    stage[0] = "rechunk"; result = result.rechunk()
stage[0] = "gravacao"
out = Path(__file__).resolve().parent / f"tmp_{variant}_{company}.parquet"
if variant == "novo_sink":
    result.lazy().sink_parquet(out, compression="zstd", row_group_size=2048, data_page_size=1024 * 1024)
else:
    result.write_parquet(out, compression="zstd", row_group_size=2048, data_page_size=1024 * 1024)
time.sleep(0.2)
sha = hashlib.sha256(out.read_bytes()).hexdigest()
if "manter" not in variant and variant != "novo_manter": out.unlink()
ref = json.loads((AUDIT / run / "reintegrado/checkpoints.json").read_text("utf8"))["completed"][f"{company}.parquet"]["sha256"]
print(json.dumps({"variante": variant, "empresa": company, "blocos": str(chunks)[:60], "pico_gb": {k: round(v, 2) for k, v in peaks.items()},
                  "sha256_igual_v10d": sha == ref}, ensure_ascii=False))
