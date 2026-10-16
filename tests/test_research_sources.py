"""Research sources in the package: snapshot HTTP client (resume, Retry-After, manifest), B3 listed-company events, BCB SGS."""
import base64
import json
from datetime import date

import httpx

from marketdata.sources.b3.listed_companies import ListedCompaniesEvents, collect_to_folder
from marketdata.sources.bcb.sgs import collect_series
from marketdata.sources.snapshot_http import SnapshotClient


def test_snapshot_client_resumes_and_honours_retry_after(tmp_path):
    calls, waits = [], []

    def handler(request):
        calls.append(str(request.url))
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"ok": True})

    client = SnapshotClient(tmp_path, min_interval=0, transport=httpx.MockTransport(handler), sleep=waits.append)
    assert client.get_json("https://x/y", "a") == {"ok": True} and waits == [7.0]
    assert client.get_json("https://x/y", "a") == {"ok": True} and len(calls) == 2  # saved response reused
    manifest = client.write_manifest(extra=1)
    assert list(manifest["files"]) == ["a.json"] and manifest["retries_this_run"][0]["status"] == 429


def test_listed_company_events_follow_the_issuer_rule(tmp_path):
    def handler(request):
        method, encoded = request.url.path.rsplit("/", 2)[-2:]
        payload = json.loads(base64.b64decode(encoded))
        if method == "GetListedSupplementCompany":
            data = {"AAAA": [{"tradingName": "ALFA S/A", "codeCVM": "1001", "stockDividends": [{"label": "DESDOBRAMENTO", "factor": "2"}]}],
                    "BBBB": [{"tradingName": "OUTRA", "codeCVM": "9999", "stockDividends": [{"label": "BONIFICACAO"}]}]}.get(payload["issuingCompany"], [])
            return httpx.Response(200, json=data)
        results = [{"typeStock": "ON", "label": "DIVIDENDO", "rate": "0,5"}] if payload["pageNumber"] == 1 else []
        return httpx.Response(200, json={"page": {"totalPages": 1}, "results": results})

    manifest = collect_to_folder(tmp_path, {"AAAA": "BR_CVM_001001", "BBBB": "BR_CVM_002002", "CCCC": "BR_CVM_003003"},
                                 {"BBBB": ["BETA"]}, {"BBBB": "BETA", "CCCC": ""}, min_interval=0, transport=httpx.MockTransport(handler))
    import polars as pl
    issuers = pl.read_parquet(tmp_path / "emissores.parquet").sort("code")
    assert issuers["status"].to_list() == ["ok", "nome_cotahist_emissor_divergente", "sem_dados"]
    assert issuers["query_name"].to_list() == ["ALFA SA", "BETA", None]  # without "/"
    assert pl.read_parquet(tmp_path / "eventos_acoes.parquet")["code"].to_list() == ["AAAA"]  # other issuer's stock events dropped
    assert manifest["cash_events"] == 2 and "supplement_AAAA.json" in manifest["files"]


def test_sgs_series_year_by_year(tmp_path):
    def handler(request):
        year = request.url.params["dataInicial"][-4:]
        return httpx.Response(200, json=[{"data": f"02/01/{year}", "valor": "0.04"}, {"data": f"03/01/{year}", "valor": "0.05"}])

    frame, manifest = collect_series(tmp_path, 12, 2024, date(2025, 3, 1), transport=httpx.MockTransport(handler))
    assert frame.height == 4 and frame["cdi_pct_dia"].to_list() == [0.04, 0.05, 0.04, 0.05] and manifest["rows"] == 4
    assert sorted(manifest["files"]) == ["12_2024.json", "12_2025.json"]
