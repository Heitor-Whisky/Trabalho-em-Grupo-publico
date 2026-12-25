"""Daily series of the Banco Central SGS (e.g. series 12, CDI in % per day), year by year, responses kept with sha256.

Replaces data/research/cdi_bcb_20261002/coletar_cdi.py: the API limits the interval per query, so each calendar year is one request;
every response is kept as it came (SnapshotClient) and the consolidated table has one row per date (repeated dates are an error).
The current year is still open: its response is never reused and its name carries the last date asked, so the file {series}_{year} only
exists for a closed year and a partial year does not stand for the whole year later.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import httpx
import polars as pl

from marketdata.sources.snapshot_http import SnapshotClient

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series}/dados"


def collect_series(folder: Path, series: int = 12, start_year: int = 2010, end: date | None = None, value_name: str = "cdi_pct_dia",
                   **client_args) -> tuple[pl.DataFrame, dict]:
    end = end or date.today()
    folder = Path(folder)
    rows = []
    with SnapshotClient(folder, min_interval=0.5, **client_args) as client:
        for year in range(start_year, end.year + 1):
            first, last = date(year, 1, 1), min(date(year, 12, 31), end)
            is_open = year >= date.today().year
            name = f"{series}_{year}_ate_{last:%Y%m%d}" if is_open else f"{series}_{year}"
            try:
                data = client.get_json(URL.format(series=series), name, reuse=not is_open,
                                       params={"formato": "json", "dataInicial": first.strftime("%d/%m/%Y"), "dataFinal": last.strftime("%d/%m/%Y")}) or []
            except httpx.HTTPStatusError as error:
                if not is_open or error.response.status_code != 404:
                    raise
                data = []  # the API answers 404 to an interval without data: the first days of January, before the first rate of the year
            rows += [{"date": datetime.strptime(x["data"], "%d/%m/%Y").date(), value_name: float(x["valor"])} for x in data]
        frame = pl.DataFrame(rows, schema={"date": pl.Date, value_name: pl.Float64})
        unique = frame.unique("date").sort("date")
        if unique.height != frame.height:
            raise ValueError("datas repetidas entre respostas da série")
        unique.write_parquet(folder / f"sgs_{series}.parquet")
        manifest = client.write_manifest(source=f"Banco Central do Brasil, SGS série {series}", url=URL.format(series=series), rows=unique.height,
                                         first=str(unique["date"].min()) if unique.height else None, last=str(unique["date"].max()) if unique.height else None)
    return unique, manifest
