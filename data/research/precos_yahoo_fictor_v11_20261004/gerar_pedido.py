"""Pedido Yahoo da BR_CVM_015423 (Atom/Fictor) para a formação v11: só símbolos .SA novos.

Executar da raiz: python data/research/precos_yahoo_fictor_v11_20261004/gerar_pedido.py
Cópia adaptada de data/research/precos_yahoo_v11_20261004/gerar_pedido.py (as 32 companhias novas). Mesma regra do pedido v6:
os símbolos .SA dos candidatos, com o ISIN como associação e o mesmo período do pedido v6 (01/01/2010 a 01/10/2026). Ficam de
fora o Ibovespa e todos os símbolos já pedidos na v6 (data/research/precos_yahoo_20261002/pedido_yahoo_v6.json), na v9
(data/research/precos_yahoo_20261003/pedido_yahoo*.json) e na v11 (data/research/precos_yahoo_v11_20261004/pedido_yahoo*.json),
cujas capturas não são refeitas.
Símbolos: o do candidato (ATOM3.SA, de data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv) e, só
como DIAGNÓSTICO, o FICT3.SA (o código do mesmo emissor desde 19/12/2024, com o seu próprio ISIN): o Yahoo pode ter migrado o
histórico do ATOM3.SA para o código novo, como fez com WDCN3.SA e ECOM3.SA nas 32. O FICT3.SA nunca é fonte de preço do
candidato (a sucessão ATOM3 -> FICT3 é recusada: é posterior ao período da companhia); serve para comparar janelas e para ver
se o Yahoo trata os proventos de 2021-2023.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V6 = json.loads((ROOT / "data/research/precos_yahoo_20261002/pedido_yahoo_v6.json").read_text("utf8"))
EARLIER_REQUESTS = sorted((ROOT / "data/research/precos_yahoo_20261003").glob("pedido_yahoo*.json")) + sorted(
    (ROOT / "data/research/precos_yahoo_v11_20261004").glob("pedido_yahoo*.json"))
BASE = ROOT / "data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv"
DIAGNOSTIC = {"FICT3.SA": "BRFICTACNOR3"}  # mesmo emissor (CVM 015423) desde 19/12/2024; só diagnóstico


def main():
    candidates = pl.read_csv(BASE, infer_schema_length=0).select("provider_symbol", "isin")
    candidates = pl.concat([candidates, pl.DataFrame({"provider_symbol": list(DIAGNOSTIC), "isin": list(DIAGNOSTIC.values())})])
    symbols = sorted(set(candidates["provider_symbol"].to_list()))
    earlier = set(V6["identifiers"])
    for p in EARLIER_REQUESTS:
        earlier |= set(json.loads(p.read_text("utf8"))["identifiers"])
    if set(symbols) & earlier:
        raise ValueError(f"símbolo já pedido na v6, na v9 ou na v11: {sorted(set(symbols) & earlier)}")
    if not all(s.endswith(".SA") for s in symbols):
        raise ValueError("símbolo sem sufixo .SA")
    isin = dict(candidates.unique("provider_symbol", keep="first").iter_rows())
    request = {"source": "yahoo", "identifiers": symbols, "start": V6["start"], "end": V6["end"], "bindings": {s: {"isin": isin[s]} for s in symbols}}
    (O / "pedido_yahoo.json").write_text(json.dumps(request, ensure_ascii=False, indent=1), encoding="utf8")
    print("pedido_yahoo.json", len(symbols), "símbolos novos:", symbols, "; período", V6["start"], "a", V6["end"],
          "; pedidos anteriores conferidos:", 1 + len(EARLIER_REQUESTS))


if __name__ == "__main__":
    main()
