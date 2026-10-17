"""Pedido Yahoo das companhias novas da v12 (fase 3): só símbolos .SA ainda não pedidos.

Executar da raiz: python data/research/precos_yahoo_v12_20261017/gerar_pedido.py [candidatos.csv ...]
Cópia adaptada de data/research/precos_yahoo_v11_20261004/gerar_pedido.py. Mesma regra do pedido v6: os símbolos .SA dos
candidatos, com o ISIN como associação e o mesmo período do pedido v6 (01/01/2010 a 01/10/2026).
Entram os candidatos de base das 56 (data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv) e os tickers das 3
antecessoras do D1 (data/research/round17/janelas_ticker_v12.csv). Ficam de fora o Ibovespa e os símbolos já pedidos na v6, na
v9, na v11 e na Fictor, cujas capturas não são refeitas (registrados em pedido_ja_coletados.csv). Com argumentos, acrescenta os
símbolos desses arquivos num pedido complementar.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V6 = json.loads((ROOT / "data/research/precos_yahoo_20261002/pedido_yahoo_v6.json").read_text("utf8"))
EARLIER = (sorted((ROOT / "data/research/precos_yahoo_20261003").glob("pedido_yahoo*.json"))
           + sorted((ROOT / "data/research/precos_yahoo_v11_20261004").glob("pedido_yahoo*.json"))
           + sorted((ROOT / "data/research/precos_yahoo_fictor_v11_20261004").glob("pedido_yahoo*.json")))
BASE = ROOT / "data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv"
WINDOWS = ROOT / "data/research/round17/janelas_ticker_v12.csv"


def main():
    sources = [Path(a) for a in sys.argv[1:]]
    if sources:
        candidates = pl.concat([pl.read_csv(ROOT / s if not s.is_absolute() else s, infer_schema_length=0).select("provider_symbol", "isin") for s in sources])
    else:
        base = pl.read_csv(BASE, infer_schema_length=0).select("provider_symbol", "isin")
        d1 = pl.read_csv(WINDOWS, infer_schema_length=0).filter(pl.col("company_id").is_in(["BR_CVM_018112", "BR_CVM_018350", "BR_CVM_022438"]))
        candidates = pl.concat([base, d1.select((pl.col("ticker") + ".SA").alias("provider_symbol"), "isin")])
    symbols = sorted(set(candidates["provider_symbol"].to_list()))
    if not all(s.endswith(".SA") for s in symbols):
        raise ValueError("símbolo sem sufixo .SA")
    earlier = {s: "v6" for s in V6["identifiers"]}
    for p in EARLIER:
        for s in json.loads(p.read_text("utf8"))["identifiers"]:
            earlier.setdefault(s, str(p.relative_to(ROOT)))
    for p in sorted(O.glob("pedido_yahoo*.json")):
        if sources or p.name != "pedido_yahoo.json":
            for s in json.loads(p.read_text("utf8"))["identifiers"]:
                earlier.setdefault(s, str(p.relative_to(ROOT)))
    already = sorted(s for s in symbols if s in earlier)
    symbols = [s for s in symbols if s not in earlier]
    isin = dict(candidates.unique("provider_symbol", keep="first").iter_rows())
    request = {"source": "yahoo", "identifiers": symbols, "start": V6["start"], "end": V6["end"], "bindings": {s: {"isin": isin[s]} for s in symbols}}
    name = "pedido_yahoo.json" if not sources else f"pedido_yahoo_complementar_{len(list(O.glob('pedido_yahoo_complementar_*.json'))) + 1}.json"
    (O / name).write_text(json.dumps(request, ensure_ascii=False, indent=1), encoding="utf8")
    if not sources:
        pl.DataFrame({"provider_symbol": already, "pedido_anterior": [earlier[s] for s in already]},
                     schema={"provider_symbol": pl.String, "pedido_anterior": pl.String}).write_csv(O / "pedido_ja_coletados.csv")
    print(name, len(symbols), "símbolos novos;", len(already), "já pedidos antes; período", V6["start"], "a", V6["end"])


if __name__ == "__main__":
    main()
