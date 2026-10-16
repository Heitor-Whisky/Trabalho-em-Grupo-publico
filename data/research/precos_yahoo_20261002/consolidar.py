"""Consolida a extração do Yahoo: precos.parquet, cobertura.csv e fontes.csv (captura e hash por símbolo).

Executar da raiz, depois do `marketdata extract`: python data/research/precos_yahoo_20261002/consolidar.py <pasta_do_snapshot> [subpasta_de_saida]
A pasta do snapshot é a impressa pelo extract ("snapshot"). Nada é baixado aqui.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.extraction_service import ExtractionBundle

O = Path(__file__).resolve().parent


def main():
    global O
    if len(sys.argv) > 2:  # e.g. v6: never overwrite the v5 tables, whose hashes are in the v5 manifests
        O = O / sys.argv[2]; O.mkdir(exist_ok=True)
    bundle = ExtractionBundle.load(sys.argv[1])
    prices = bundle.tables["prices"].select("provider_symbol", "isin", "date", "open", "high", "low", "close", "adjusted_close",
                                            "adjusted_close_returned", "volume", "currency", "timezone").sort("provider_symbol", "date")
    prices.write_parquet(O / "precos.parquet", compression="zstd")
    bundle.tables["coverage"].write_csv(O / "cobertura.csv")
    rows = []
    for snapshot in bundle.manifest.get("diagnostics", {}).get("snapshots", []):
        rows.append({"provider_symbol": snapshot["query"]["symbol"], "status": snapshot["status"], "snapshot": snapshot["path"],
                     "chart_sha256": snapshot.get("hashes", {}).get("chart.json"), "obtained_at": snapshot.get("obtained_at")})
    pl.DataFrame(rows).sort("provider_symbol").write_csv(O / "fontes.csv")
    summary = {"snapshot": str(bundle.path), "symbols": prices["provider_symbol"].n_unique(), "rows": prices.height,
               "first": str(prices["date"].min()), "last": str(prices["date"].max()),
               "status": pl.DataFrame(rows).group_by("status").len().to_dicts()}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
