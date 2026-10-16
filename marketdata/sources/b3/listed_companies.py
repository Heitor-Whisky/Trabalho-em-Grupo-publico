"""B3 listed-companies events (cash dividends and stock events) by issuer code, from the public queries of the B3 companies site.

Endpoint: sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall (payload base64 JSON in the path), the same used by
data/research/eventos_b3_*/coletar_eventos.py, which this module replaces:
- GetListedSupplementCompany {issuingCompany}: trading name, CVM code and stock events (split, reverse split, bonus, spin-off...)
  with factor, record date and ISIN. The list is not complete (events B3 does not register are handled by the COTAHIST ex marks);
- GetListedCashDividends {tradingName, page}: cash events (dividend, interest on equity, capital return) with value per share and
  record date, paginated.
Issuer rule (as in every collection since v8): the registered trading name is used only when the registry is of the same issuer
(same CVM code as the company, or the name equals one of the code's COTAHIST names); otherwise the last COTAHIST name of the code is
queried and the registry's stock events are discarded (status nome_cotahist_emissor_divergente). Names are queried without "/"
("S/A" returns nothing). Responses are kept as they came (SnapshotClient) with sha256 in the manifest.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional

import polars as pl

from marketdata.sources.snapshot_http import SnapshotClient, b64_payload

BASE = "https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/"


def normalized(name: Optional[str]) -> str:
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", (name or "").upper()).split())


def query_name(name: str) -> str:
    return " ".join(name.replace("/", "").split())


class ListedCompaniesEvents:
    def __init__(self, client: SnapshotClient):
        self.client = client

    def call(self, method: str, payload: dict, name: str):
        return self.client.get_json(BASE + method + "/" + b64_payload(payload), name)

    def supplement(self, code: str) -> Optional[dict]:
        data = self.call("GetListedSupplementCompany", {"issuingCompany": code, "language": "pt-br"}, f"supplement_{code}")
        return data[0] if data else None

    def cash_dividends(self, code: str, trading_name: str, prefix: Optional[str] = None, page_size: int = 120) -> list[dict]:
        rows, page, pages = [], 1, 1
        prefix = prefix or f"cash_{code}"
        while page <= pages and trading_name:
            data = self.call("GetListedCashDividends", {"language": "pt-br", "pageNumber": page, "pageSize": page_size, "tradingName": trading_name},
                             f"{prefix}_{page}") or {}
            pages = (data.get("page") or {}).get("totalPages", 0) or 0
            rows += [{"code": code, "trading_name": trading_name, **x} for x in data.get("results") or []]
            page += 1
        return rows

    def collect(self, company_of: dict[str, str], cotahist_names: dict[str, Iterable[str]], cotahist_last: dict[str, str]):
        """Issuers, cash events and stock events of the codes (code -> company_id), with the issuer rule above."""
        issuers, cash, stock = [], [], []
        for code in sorted(company_of):
            info = self.supplement(code)
            registered = (info.get("tradingName") or "").strip() if info else ""
            code_cvm = info.get("codeCVM") if info else None
            same_cvm = bool(code_cvm) and f"BR_CVM_{str(code_cvm).zfill(6)}" == company_of[code]
            same_name = normalized(registered) in {normalized(n) for n in cotahist_names.get(code, [])}
            if info and (same_cvm or same_name):
                trading, status, legacy = registered, "ok", registered
                stock += [{"code": code, **s} for s in info.get("stockDividends") or []]
            elif info:
                trading, status, legacy = cotahist_last.get(code) or "", "nome_cotahist_emissor_divergente", registered
            else:
                trading = cotahist_last.get(code) or ""
                status, legacy = ("nome_cotahist" if trading else "sem_dados"), trading
            name = query_name(trading)
            prefix = f"cash_{code}" if name == legacy else f"cash_{code}_{re.sub(r'[^A-Z0-9]+', '_', name.upper()).strip('_')}"
            issuers.append({"code": code, "company_id": company_of[code], "registered_name": registered or None, "code_cvm": code_cvm,
                            "same_cvm": same_cvm, "same_name_as_cotahist": same_name, "query_name": name or None,
                            "first_collection_name": legacy or None, "status": status})
            cash += self.cash_dividends(code, name, prefix) if name else []
        return (pl.DataFrame(issuers, infer_schema_length=None), pl.DataFrame(cash, infer_schema_length=None),
                pl.DataFrame(stock, infer_schema_length=None))


def collect_to_folder(folder: Path, company_of: dict[str, str], cotahist_names: dict, cotahist_last: dict, **client_args) -> dict:
    """Collect into ``folder`` (respostas/, emissores.parquet, eventos_dinheiro.parquet, eventos_acoes.parquet, manifest.json)."""
    folder = Path(folder)
    with SnapshotClient(folder, **client_args) as client:
        issuers, cash, stock = ListedCompaniesEvents(client).collect(company_of, cotahist_names, cotahist_last)
        issuers.write_parquet(folder / "emissores.parquet")
        cash.write_parquet(folder / "eventos_dinheiro.parquet")
        stock.write_parquet(folder / "eventos_acoes.parquet")
        return client.write_manifest(source=BASE, codes=sorted(company_of), cash_events=cash.height, stock_events=stock.height,
                                     issuers_by_status=issuers.group_by("status").len().sort("status").to_dicts() if issuers.height else [])
