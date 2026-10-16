"""Pedido Yahoo das 58 companhias recuperadas na round14 (etapa 7c da base v9): só símbolos novos.

Executar da raiz: python data/research/precos_yahoo_20261003/gerar_pedido.py [candidatos.csv ...]
Mesma regra do pedido v6 (data/research/precos_yahoo_20261002/gerar_pedido_v6.py): os símbolos .SA dos candidatos, com
o ISIN como associação e o mesmo período (01/01/2010 a 01/10/2026). Ficam de fora o Ibovespa e os 413 símbolos do pedido
v6, cujas capturas não são refeitas (a extração deles continua em data/research/precos_yahoo_20261002/v6).
Sem argumento, lê os candidatos de base das recuperadas; com argumentos, acrescenta os símbolos desses arquivos
(renomeações validadas depois da primeira coleta) num pedido complementar.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V6 = json.loads((ROOT / "data/research/precos_yahoo_20261002/pedido_yahoo_v6.json").read_text("utf8"))
BASE = ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"


def main():
    sources = [Path(a) for a in sys.argv[1:]] or [BASE]
    candidates = pl.concat([pl.read_csv(ROOT / s if not s.is_absolute() else s, infer_schema_length=0).select("provider_symbol", "isin") for s in sources])
    symbols = sorted(set(candidates["provider_symbol"].to_list()))
    if set(symbols) & set(V6["identifiers"]):
        raise ValueError(f"símbolo já pedido na v6: {sorted(set(symbols) & set(V6['identifiers']))}")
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
    print(name, len(symbols), "símbolos novos")


if __name__ == "__main__":
    main()
