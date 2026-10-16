"""Pico da gravação em alternativas: python variantes_escrita.py {polars_rg256,pyarrow_sequencial} RUN EMPRESA
Confere que o arquivo relido pelo polars é idêntico (valores e tipos) ao quadro gravado."""
import json, sys, threading, time
from pathlib import Path
import polars as pl, psutil, pyarrow.parquet as pq
from marketdata.services.analytical_contract import apply_contract
variant, run, company = sys.argv[1:4]
AUDIT = Path.cwd() / "data/audits/v10d_20261001"
contract = json.loads((AUDIT / "dependency_contract_v10d.json").read_text("utf8"))
peaks, stage = {}, ["contrato"]
def sampler():
    p = psutil.Process()
    while True:
        peaks[stage[0]] = max(peaks.get(stage[0], 0), p.memory_info().rss / 1e9); time.sleep(0.05)
threading.Thread(target=sampler, daemon=True).start()
result, _ = apply_contract(pl.read_parquet(AUDIT / run / "regeneracao/integration_partitions" / f"{company}.parquet"), contract)
out = Path(__file__).resolve().parent / f"tmp_{variant}_{company}.parquet"
stage[0] = "gravacao"; start = time.time()
if variant == "polars_rg256":
    result.write_parquet(out, compression="zstd", row_group_size=256, data_page_size=1024 * 1024)
else:
    writer = None
    for offset in range(0, result.height, 2048):
        table = result.slice(offset, 2048).to_arrow(compat_level=pl.CompatLevel.oldest())
        if writer is None:
            writer = pq.ParquetWriter(out, table.schema, compression="zstd", data_page_size=1024 * 1024)
        writer.write_table(table, row_group_size=2048); del table
    writer.close()
seconds = round(time.time() - start, 1); stage[0] = "releitura"
back = pl.read_parquet(out)
same = back.equals(result) and back.schema == result.schema
diff = {c: f"{result.schema[c]} vs {back.schema[c]}" for c in result.columns if result.schema[c] != back.schema.get(c)}
size = out.stat().st_size; out.unlink()
print(json.dumps({"variante": variant, "empresa": company, "pico_gb": {k: round(v, 2) for k, v in peaks.items()}, "segundos_gravacao": seconds,
                  "mb": round(size / 1e6, 1), "relido_identico": same, "tipos_diferentes": diff}, ensure_ascii=False))
