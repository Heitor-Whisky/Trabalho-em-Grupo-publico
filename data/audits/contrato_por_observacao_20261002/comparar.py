"""Contrato por observação: compara a saída nova com as partições reintegradas gravadas na v10d.

Executar da raiz:
  python data/audits/contrato_por_observacao_20261002/comparar.py RUN [--company ID ...] [--piso GB]
RUN = restated_completo ou pit_completo. A referência é o reintegrado da v10d desse run
(restated: mesmo código, versão antiga do contrato). Uma companhia por vez, em sequência;
se a memória livre cair abaixo do piso, a execução para. Resultado em comparacao_<RUN>.jsonl
(uma linha por companhia; companhias já gravadas são puladas ao retomar).
"""
import argparse
import json
import threading
import time
from pathlib import Path
import os

import polars as pl
import psutil

from marketdata.services.analytical_contract import apply_contract

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
AUDIT = ROOT / "data/audits/v10d_20261001"


def watchdog(floor):
    while True:
        if psutil.virtual_memory().available / 1e9 < floor:
            print(f"memória livre abaixo de {floor} GB: interrompendo", flush=True)
            os._exit(3)
        time.sleep(1)


def same(new, old):
    """Exact equality; if not, report which columns differ (dtype or values)."""
    if new.equals(old) and new.schema == old.schema:
        return True, {}
    diff = {}
    for c in sorted(set(new.columns) | set(old.columns)):
        if c not in new.columns or c not in old.columns:
            diff[c] = "coluna ausente em " + ("nova" if c not in new.columns else "referência"); continue
        if new.schema[c] != old.schema[c]:
            diff[c] = f"dtype {new.schema[c]} vs {old.schema[c]}"
        elif not new.get_column(c).equals(old.get_column(c)):
            diff[c] = "valores"
    if new.columns != old.columns and not diff:
        diff["__ordem_colunas__"] = "ordem diferente"
    if new.height != old.height:
        diff["__linhas__"] = f"{new.height} vs {old.height}"
    return False, diff


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--company", action="append")
    parser.add_argument("--piso", type=float, default=6.0)
    args = parser.parse_args()
    threading.Thread(target=watchdog, args=(args.piso,), daemon=True).start()
    source = AUDIT / args.run / "regeneracao/integration_partitions"
    reference = AUDIT / args.run / "reintegrado/partitions"
    contract = json.loads((AUDIT / "dependency_contract_v10d.json").read_text("utf8"))
    out = O / f"comparacao_{args.run}.jsonl"
    done = {json.loads(l)["company"] for l in out.read_text("utf8").splitlines()} if out.exists() else set()
    files = sorted(source.glob("*.parquet"))
    if not files or not reference.is_dir():
        # The v10d partitions were removed in data/maintenance/limpeza_20261003; the stored results stay in comparacao_*.jsonl.
        raise SystemExit(f"Sem partições de origem ou de referência em {AUDIT / args.run} (removidas na limpeza de 03/10/2026)")
    if args.company:
        files = [f for f in files if f.stem in args.company]
    for f in files:
        if f.stem in done:
            continue
        start = time.time()
        new, changes = apply_contract(pl.read_parquet(f), contract)
        elapsed = time.time() - start
        ok, diff = same(new, pl.read_parquet(reference / f.name))
        record = {"company": f.stem, "equal": ok, "diff": diff, "rows": new.height, "changes": changes.height,
                  "seconds": round(elapsed, 1), "peak_wset_gb": round(psutil.Process().memory_info().peak_wset / 1e9, 2)}
        del new, changes
        with out.open("a", encoding="utf8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
