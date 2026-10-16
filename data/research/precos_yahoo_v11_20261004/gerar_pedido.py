"""Pedido Yahoo das 32 companhias novas da v11 (fase 4 do plano v11): só símbolos .SA novos.

Executar da raiz: python data/research/precos_yahoo_v11_20261004/gerar_pedido.py [candidatos.csv ...]
Cópia adaptada de data/research/precos_yahoo_20261003/gerar_pedido.py (a coleta das 58). Mesma regra do pedido v6: os
símbolos .SA dos candidatos, com o ISIN como associação e o mesmo período do pedido v6 (01/01/2010 a 01/10/2026). Ficam de
fora o Ibovespa e todos os símbolos já pedidos na v6 (data/research/precos_yahoo_20261002/pedido_yahoo_v6.json) e na v9
(data/research/precos_yahoo_20261003/pedido_yahoo*.json), cujas capturas não são refeitas.
Sem argumento, lê os candidatos de base das 32 (data/audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv);
com argumentos, acrescenta os símbolos desses arquivos (renomeações validadas depois da primeira coleta) num pedido
complementar.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V6 = json.loads((ROOT / "data/research/precos_yahoo_20261002/pedido_yahoo_v6.json").read_text("utf8"))
V9_REQUESTS = sorted((ROOT / "data/research/precos_yahoo_20261003").glob("pedido_yahoo*.json"))
BASE = ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv"


def main():
    sources = [Path(a) for a in sys.argv[1:]] or [BASE]
    candidates = pl.concat([pl.read_csv(ROOT / s if not s.is_absolute() else s, infer_schema_length=0).select("provider_symbol", "isin") for s in sources])
    symbols = sorted(set(candidates["provider_symbol"].to_list()))
    earlier = set(V6["identifiers"])
    for p in V9_REQUESTS:
        earlier |= set(json.loads(p.read_text("utf8"))["identifiers"])
    if set(symbols) & earlier:
        raise ValueError(f"símbolo já pedido na v6 ou na v9: {sorted(set(symbols) & earlier)}")
    if not all(s.endswith(".SA") for s in symbols):
        raise ValueError("símbolo sem sufixo .SA")
    previous = set()
    for p in sorted(O.glob("pedido_yahoo*.json")):
        if sys.argv[1:] or p.name != "pedido_yahoo.json":
            previous |= set(json.loads(p.read_text("utf8"))["identifiers"])
    symbols = [s for s in symbols if s not in previous]
    isin = dict(candidates.unique("provider_symbol", keep="first").iter_rows())
    request = {"source": "yahoo", "identifiers": symbols, "start": V6["start"], "end": V6["end"], "bindings": {s: {"isin": isin[s]} for s in symbols}}
    name = "pedido_yahoo.json" if not sys.argv[1:] else f"pedido_yahoo_complementar_{len(list(O.glob('pedido_yahoo_complementar_*.json'))) + 1}.json"
    (O / name).write_text(json.dumps(request, ensure_ascii=False, indent=1), encoding="utf8")
    print(name, len(symbols), "símbolos novos;", "período", V6["start"], "a", V6["end"], "; pedidos anteriores conferidos:", 1 + len(V9_REQUESTS))


if __name__ == "__main__":
    main()
