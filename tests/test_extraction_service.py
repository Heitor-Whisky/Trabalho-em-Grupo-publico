"""Bounded, offline regression tests for standalone source extraction."""
from datetime import date, datetime, timezone
import io
import json
import zipfile
from pathlib import Path
import polars as pl
import pytest
from marketdata.services.extraction_service import ExtractionRequest, ExtractionService, ExtractionBundle
from marketdata.sources.yahoo import normalize_chart, YahooSource, OPTIONS


def chart():
    stamps = [int(datetime(2023, 5, d, 13, tzinfo=timezone.utc).timestamp()) for d in [2, 3, 4]]
    return {"meta": {"symbol": "TEST.SA", "exchangeTimezoneName": "America/Sao_Paulo", "currency": "BRL"},
        "timestamp": stamps, "indicators": {"quote": [{"open": [10, 11, None], "high": [12, 12, None],
        "low": [9, 10, None], "close": [11, 11, None], "volume": [100, 0, None]}]},
        "events": {"dividends": {"x": {"date": stamps[1], "amount": 0.5}}}}


def test_yahoo_original_nulls_local_dates_and_inclusive_bounds():
    p, e = normalize_chart(chart(), "TEST.SA", date(2023, 5, 3), date(2023, 5, 4))
    assert p["date"].to_list() == [date(2023, 5, 3), date(2023, 5, 4)]
    assert p["adjusted_close"].null_count() == 2
    assert p["volume"].to_list() == [0, None]
    assert p["close"].to_list() == [11, None]
    assert e["amount"].to_list() == [.5]
    assert not OPTIONS["auto_adjust"] and not OPTIONS["repair"] and OPTIONS["keepna"]



def _with_quote(c, stamp, **quote):
    """O último negócio como mais uma barra, com o carimbo da cotação e abertura, máxima e mínima zeradas (Yahoo, 29/12/2026, antes da abertura)."""
    c["timestamp"].append(stamp)
    c["meta"]["regularMarketTime"] = stamp
    for field, value in ({"open": 0.0, "high": 0.0, "low": 0.0, "close": c["indicators"]["quote"][0]["close"][-2], "volume": 0} | quote).items():
        c["indicators"]["quote"][0][field].append(value)
    return c


def test_the_last_quote_sent_as_a_bar_is_not_a_session():
    late = int(datetime(2023, 5, 5, 1, 31, tzinfo=timezone.utc).timestamp())  # 22h31 do dia 4 em São Paulo
    args = "TEST.SA", date(2023, 5, 2), date(2023, 5, 4)
    assert normalize_chart(_with_quote(chart(), late), *args)[0].equals(normalize_chart(chart(), *args)[0])
    only = chart()
    only["timestamp"], only["indicators"]["quote"][0] = [], {f: [] for f in ("open", "high", "low", "volume")} | {"close": [150.0, 150.0]}
    _with_quote(only, late)
    only["indicators"]["quote"][0]["close"] = [150.0]
    assert normalize_chart(only, *args)[0].is_empty()  # EMAE3: o provedor apagou o histórico e deixou só a cotação


@pytest.mark.parametrize("quote", [{"open": 10.0, "high": 11.0, "low": 9.0}, {"volume": 5}])
def test_a_repeated_date_with_a_price_or_a_trade_is_still_refused(quote):
    late = int(datetime(2023, 5, 5, 1, 31, tzinfo=timezone.utc).timestamp())
    with pytest.raises(ValueError, match="duplicadas"):
        normalize_chart(_with_quote(chart(), late, **quote), "TEST.SA", date(2023, 5, 2), date(2023, 5, 4))


def test_yahoo_returned_adjusted_and_explicit_binding():
    c = chart()
    c["indicators"]["adjclose"] = [{"adjclose": [7.1, None, 7.2]}]
    p, _ = normalize_chart(c, "TEST.SA", date(2023, 5, 2), date(2023, 5, 4), {"instrument_id": "external-1"})
    assert p["adjusted_close"].to_list() == [7.1, None, 7.2]
    assert p["instrument_id"].unique().to_list() == ["external-1"]


def test_yahoo_split_after_many_cash_events_preserves_optional_fields():
    c = chart()
    stamp = c['timestamp'][1]
    c['events'] = {
        'dividends': {str(i): {'date': stamp, 'amount': .25} for i in range(150)},
        'splits': {'late': {'date': stamp, 'numerator': 80, 'denominator': 40, 'splitRatio': '80:40'}},
    }
    prices, events = normalize_chart(c, 'TEST.SA', date(2023, 5, 2), date(2023, 5, 4))
    assert prices.height == 3 and events.height == 151
    assert events['split_ratio'].null_count() == 150
    split = events.filter(pl.col('event_type') == 'splits').row(0, named=True)
    assert (split['split_ratio'], split['numerator'], split['denominator']) == ('80:40', 80., 40.)


@pytest.mark.parametrize("change", ["symbol", "timezone", "duplicate"])
def test_yahoo_ambiguous_provider_response_rejected(change):
    c = chart()
    if change == "symbol": c["meta"]["symbol"] = "SUCCESSOR.SA"
    elif change == "timezone": c["meta"].pop("exchangeTimezoneName")
    else: c["timestamp"][1] = c["timestamp"][0]
    with pytest.raises(ValueError):
        normalize_chart(c, "TEST.SA", date(2023, 5, 2), date(2023, 5, 4))


def cvm_archive(tmp_path):
    path = tmp_path / "dfp_cia_aberta_2023.zip"
    fields = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA\n"
    meta = "CNPJ_CIA;DT_REFER;VERSAO;DT_RECEB;ID_DOC;LINK_DOC\n"
    rows = []
    for v, received in [(1, "2024-03-01"), (2, "2024-05-01")]:
        meta += f"01.234.567/0001-00;2023-12-31;{v};{received};doc{v};https://dados.cvm.gov.br\n"
        for code, name, val in [("3.11", "Lucro total", "10.00"), ("3.11.01", "Controladores", "8.00"), ("3.01.99", "Conta customizada", "0.00")]:
            rows.append(f"01.234.567/0001-00;2023-12-31;{v};Teste;000123;DF Consolidado - DRE;REAL;MIL;ÚLTIMO;2023-01-01;2023-12-31;{code};{name};{val}\n")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("dfp_cia_aberta_2023.csv", meta.encode("latin1"))
        z.writestr("dfp_cia_aberta_DRE_con_2023.csv", (fields + "".join(rows)).encode("latin1"))
    return path


@pytest.mark.parametrize("mode,cut,rows", [("all", None, 6), ("latest", None, 3), ("as_of", "2024-04-01", 3)])
def test_standalone_cvm_versions_custom_accounts_and_exports(tmp_path, mode, cut, rows):
    cvm_archive(tmp_path)
    svc = ExtractionService(tmp_path / "out", [tmp_path])
    req = ExtractionRequest(source="cvm", identifiers=["123", "000123"], start="2023-01-01", end="2023-12-31", documents=["dfp", "dfp"], versions=mode, as_of_date=cut)
    a = svc.run(req, offline=True)
    b = svc.run(req, offline=True)
    assert a.tables["statements"].height == b.tables["statements"].height == rows
    frame = a.tables["statements"]
    assert set(frame["account_code"]) == {"3.11", "3.11.01", "3.01.99"}
    assert frame["cd_cvm"].unique().to_list() == ["000123"]
    assert frame["cnpj"].unique().to_list() == ["01234567000100"]
    if mode == "as_of": assert frame["filing_version"].unique().to_list() == [1]
    for fmt in ["parquet", "csv", "xlsx"]:
        with zipfile.ZipFile(io.BytesIO(a.export_bytes(fmt))) as z:
            assert "manifest.json" in z.namelist()
            assert f"statements.{fmt}" in z.namelist()
    assert ExtractionBundle.load(a.path).tables["statements"].equals(frame)
    (a.path / "statements.parquet").write_bytes(b"broken")
    with pytest.raises(ValueError): ExtractionBundle.load(a.path)


def test_b3_boundaries_and_isin_not_alias_join(tmp_path, monkeypatch):
    import marketdata.services.extraction_service as module
    monkeypatch.setattr(ExtractionService, "_archive", lambda *a: (tmp_path / "file.zip", {"sha256": "test", "status": "local_valid_zip"}))
    monkeypatch.setattr(module.CotahistParser, "parse", lambda *a, **k: pl.DataFrame({"date": ["2023-01-01", "2023-01-02", "2023-01-03"], "ticker": ["TEST3"]*3, "isin": ["OLD", "NEW", "NEW"], "volume": [1., 2., 3.], "bdi_code": ["02"]*3}))
    req = ExtractionRequest(source="b3", identifiers=["TEST3"], start="2023-01-02", end="2023-01-03", bindings={"TEST3": {"isin": "NEW"}})
    b = ExtractionService(tmp_path).run(req, offline=True)
    assert b.tables["prices"].height == 2
    assert b.tables["prices"]["volume"].to_list() == [2., 3.]


def test_offline_missing_is_not_zero_negotiation(tmp_path):
    req = ExtractionRequest(source="b3", identifiers=["TEST3"], start="2023-01-02", end="2023-01-03")
    b = ExtractionService(tmp_path).run(req, offline=True)
    assert b.tables["prices"].is_empty()
    assert b.tables["coverage"]["status"][0] == "source_unavailable_or_failed"


def test_yahoo_snapshot_cache_idempotence(tmp_path, monkeypatch):
    from marketdata.utils.files import compute_file_sha256
    calls = []
    def download(self, query, root):
        calls.append(query)
        folder = root / "snapshot"
        folder.mkdir(parents=True)
        (folder / "chart.json").write_text(json.dumps(chart()))
        (folder / "manifest.json").write_text(json.dumps({"query": query, "status": "observed", "hashes": {"chart.json": compute_file_sha256(folder / "chart.json")}}))
        return folder
    monkeypatch.setattr(YahooSource, "_download", download)
    req = ExtractionRequest(source="yahoo", identifiers=["TEST.SA"], start="2023-05-02", end="2023-05-04")
    svc = ExtractionService(tmp_path)
    a, b = svc.run(req), svc.run(req, offline=True)
    assert len(calls) == 1 and a.tables["prices"].equals(b.tables["prices"])
    assert a.tables["prices"].height == 3
    next((tmp_path / "yahoo").rglob("chart.json")).write_text("{}")
    corrupted = svc.run(req, offline=True)
    assert corrupted.tables["prices"].is_empty()


def test_export_service_respects_explicit_config(tmp_path):
    from marketdata.config import AppConfig
    from marketdata.services.export_service import ExportService
    cfg = AppConfig()
    cfg.storage.database_path = tmp_path / "isolated.duckdb"
    assert ExportService(config=cfg).md.config.storage.database_path == cfg.storage.database_path


def test_ui_filter_change_invalidates_download(tmp_path):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "ui/app_pages/0_extrair.py")).run()
    at.text_input(key="extract_ids_cvm").set_value("000123")
    at.text_input(key="extract_workspace").set_value(str(tmp_path / "workspace"))
    at.text_area(key="extract_raw").set_value(str(tmp_path / "no-files"))
    at.run()
    at.button[0].click().run()
    assert not at.exception
    assert "extract_result" in at.session_state
    assert len(at.get("download_button")) == 1
    at.text_input(key="extract_ids_cvm").set_value("000456").run()
    assert not at.exception and len(at.get("download_button")) == 0


def test_yahoo_extra_pins_the_validated_yfinance():
    import tomllib
    from marketdata.sources.yahoo import YFINANCE
    project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text("utf8"))
    assert project["project"]["optional-dependencies"]["yahoo"] == [f"yfinance=={YFINANCE}"]


def test_yahoo_bounded_network_failures(tmp_path, monkeypatch):
    yf = pytest.importorskip("yfinance")
    import marketdata.sources.yahoo as module
    calls = []
    class FailedTicker:
        _data = object()
        def history(self, **kwargs):
            calls.append(kwargs)
            raise TimeoutError("synthetic timeout")
    monkeypatch.setattr(yf, "Ticker", lambda symbol: FailedTicker())
    monkeypatch.setattr(module.time, "sleep", lambda delay: None)
    req = ExtractionRequest(source="yahoo", identifiers=["TEST.SA"], start="2023-05-02", end="2023-05-04")
    tables, diagnostics = YahooSource(tmp_path).fetch(req)
    assert len(calls) == 2 and calls[0]["end"] == "2023-05-05"
    assert calls[0]["auto_adjust"] is False and calls[0]["repair"] is False
    assert tables["prices"].is_empty()
    assert tables["coverage"]["status"][0] == "access_failed"
    assert diagnostics["snapshots"][0]["error_type"] == "TimeoutError"
