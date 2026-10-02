"""CDI diário (Banco Central, SGS série 12, % ao dia) de 2010 a 01/10/2026.

Executar da raiz: python data/research/cdi_bcb_20261002/coletar_cdi.py
A API limita o intervalo por consulta; a coleta é feita ano a ano, com novas tentativas.
Cada resposta é guardada como veio (respostas/<ano>.json) com sha256 em manifest.json.
Saída consolidada: cdi_diario.parquet (date, cdi_pct_dia), uma linha por dia útil.
"""
import hashlib
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

import polars as pl
import requests

O = Path(__file__).resolve().parent
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"


def fetch(start, end):
    for attempt in range(5):
        r = requests.get(URL, params={"formato": "json", "dataInicial": start.strftime("%d/%m/%Y"), "dataFinal": end.strftime("%d/%m/%Y")}, timeout=60)
        if r.status_code == 200:
            return r
        time.sleep(3 * (attempt + 1))
    r.raise_for_status()


def main():
    (O / "respostas").mkdir(exist_ok=True)
    manifest = {"source": "Banco Central do Brasil, SGS série 12 (Taxa de juros - CDI, % a.d.)", "url": URL,
                "obtained_at": datetime.now(timezone.utc).isoformat(), "files": {}}
    rows = []
    for year in range(2010, 2027):
        start, end = date(year, 1, 1), min(date(year, 12, 31), date(2026, 10, 1))
        r = fetch(start, end)
        path = O / "respostas" / f"{year}.json"
        path.write_bytes(r.content)
        manifest["files"][path.name] = {"sha256": hashlib.sha256(r.content).hexdigest(), "dataInicial": str(start), "dataFinal": str(end)}
        rows += [{"date": datetime.strptime(x["data"], "%d/%m/%Y").date(), "cdi_pct_dia": float(x["valor"])} for x in r.json()]
        time.sleep(0.5)
    cdi = pl.DataFrame(rows).unique("date").sort("date")
    if cdi.height != len(rows):
        raise ValueError("Datas repetidas entre respostas")
    cdi.write_parquet(O / "cdi_diario.parquet")
    manifest |= {"rows": cdi.height, "first": str(cdi["date"].min()), "last": str(cdi["date"].max()),
                 "parquet_sha256": hashlib.sha256((O / "cdi_diario.parquet").read_bytes()).hexdigest()}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["rows", "first", "last"]}))


if __name__ == "__main__":
    main()
