"""Pedido Yahoo v6: todos os candidatos por classe (data/audits/formacao_v6_20261002/candidatos/candidatos.csv) + ^BVSP.

Executar da raiz: python data/research/precos_yahoo_20261002/gerar_pedido_v6.py
Mesmo período e mesmas associações (ISIN) do pedido v5 para os símbolos já coletados, de modo que o
extrator reaproveita as capturas existentes; símbolos novos levam o ISIN da planilha; o índice não tem associação.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
old = json.loads((O / "pedido_yahoo.json").read_text("utf8"))
candidates = pl.read_csv(ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos.csv", infer_schema_length=0)
bindings = dict(old["bindings"])
for row in candidates.select("provider_symbol", "isin").unique("provider_symbol").iter_rows(named=True):
    bindings.setdefault(row["provider_symbol"], {"isin": row["isin"]})
symbols = sorted(set(candidates["provider_symbol"].to_list()) | {"^BVSP"})
request = {"source": "yahoo", "identifiers": symbols, "start": old["start"], "end": old["end"],
           "bindings": {s: bindings[s] for s in symbols if s in bindings}}
(O / "pedido_yahoo_v6.json").write_text(json.dumps(request, ensure_ascii=False, indent=1), encoding="utf8")
print(len(symbols), "símbolos;", len(set(symbols) & set(old["identifiers"])), "já coletados;", len(set(symbols) - set(old["identifiers"])), "novos")
