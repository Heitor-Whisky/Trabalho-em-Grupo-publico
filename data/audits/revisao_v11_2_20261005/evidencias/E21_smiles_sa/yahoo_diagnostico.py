"""E21: consulta DIAGNÓSTICA ao Yahoo (endpoint chart, um símbolo, máximo de histórico) do SMLE3.SA. Não é fonte de preço: a fonte
prevista do candidato é a série B3 (COTAHIST com proventos documentados, data/research/serie_b3_smiles_v11_2_20261005).

Executar da raiz do projeto:
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/yahoo_diagnostico.py
Uma única requisição GET (sem nova tentativa) a https://query2.finance.yahoo.com/v8/finance/chart/SMLE3.SA com period1=0 (máximo
de histórico), intervalo diário e eventos de proventos. A resposta é gravada como veio em fontes/yahoo_chart_SMLE3.SA.json e
registrada em fontes.json (url, sha256, consultado_em UTC). O resumo (status HTTP, código de erro do Yahoo, número de barras,
primeira e última data, proventos) vai para yahoo_SMLE3.json.
"""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

O = Path(__file__).resolve().parent
F = O / "fontes"
SYMBOL = "SMLE3.SA"
HEADERS = {"User-Agent": "Mozilla/5.0 (pesquisa academica; leitura de fonte publica)"}


def main():
    F.mkdir(exist_ok=True)
    name = f"yahoo_chart_{SYMBOL}.json"
    reg = json.loads((O / "fontes.json").read_text("utf8"))
    if any(r["arquivo"] == f"fontes/{name}" for r in reg):
        raise SystemExit("consulta já registrada (uma só consulta diagnóstica): " + name)
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{SYMBOL}?period1=0&period2={int(time.time())}"
           "&interval=1d&events=div%2Csplits&includeAdjustedClose=true")
    r = requests.get(url, headers=HEADERS, timeout=60)
    data = r.content
    (F / name).write_bytes(data)
    reg.append({"url": url, "arquivo": f"fontes/{name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                "content_type": r.headers.get("content-type"), "tipo_conferido": "json" if data[:1] in (b"{", b"[") else "desconhecido",
                "consultado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data_disponibilidade": None,
                "descricao": f"Yahoo Finance, endpoint chart v8, {SYMBOL}, máximo de histórico (consulta diagnóstica única; HTTP {r.status_code})"})
    (O / "fontes.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf8")
    summary = {"symbol": SYMBOL, "url": url, "http_status": r.status_code, "sha256": reg[-1]["sha256"], "consultado_em": reg[-1]["consultado_em"]}
    try:
        body = r.json()
    except ValueError:
        body = None
    chart = (body or {}).get("chart", {})
    summary["yahoo_error"] = chart.get("error")
    result = (chart.get("result") or [None])[0]
    if result:
        ts = result.get("timestamp") or []
        quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
        closes = [c for c in quote.get("close") or [] if c is not None]
        to_date = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
        meta = result.get("meta") or {}
        divs = (result.get("events") or {}).get("dividends") or {}
        summary.update({"serie_existe": bool(ts), "barras": len(ts), "barras_com_fechamento": len(closes),
                        "primeira": to_date(ts[0]) if ts else None, "ultima": to_date(ts[-1]) if ts else None,
                        "meta": {k: meta.get(k) for k in ("symbol", "currency", "exchangeName", "instrumentType", "firstTradeDate", "dataGranularity", "validRanges")},
                        "proventos": sorted((to_date(int(k)), v.get("amount")) for k, v in divs.items())})
    else:
        summary["serie_existe"] = False
    (O / "yahoo_SMLE3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "proventos"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
