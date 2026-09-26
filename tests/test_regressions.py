"""Regression tests for financial correctness, safe publication and UI contracts."""

import io
import zipfile
from pathlib import Path
import httpx
import pandas as pd
import polars as pl
import pytest
import yaml
from marketdata.analytics.statements import select_periods
from marketdata.pipeline.gold import build_metrics, mapping_path, evaluate_formula
from marketdata.services.export_service import ExportService
from marketdata.services.market_service import MarketService
from marketdata.services.financial_service import FinancialService
from marketdata.sources.base import BaseDownloader
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.validation.prices import validate_prices_dataframe
from marketdata.validation.financials import validate_balance_sheet_equation
from conftest import make_cotahist_line


def row(ref="2023-12-31", value=500.0, **extra):
    result = dict(
        company_id="BR_CVM_009512",
        cnpj="33000167000101",
        cd_cvm="009512",
        reference_date=ref,
        fiscal_year=int(ref[:4]),
        quarter=(int(ref[5:7]) - 1) // 3 + 1,
        period_type="ANNUAL" if ref.endswith("12-31") else "QUARTERLY",
        statement_type="DRE",
        consolidated=True,
        account_code="3.01",
        account_name="Receita de Venda de Bens e/ou Serviços",
        value=value,
        value_normalized=value,
        scale="UNIDADE",
        currency="REAL",
        unit="BRL",
        exercise_order="ÚLTIMO",
        filing_version=1,
        filing_date="2024-03-08",
        start_date=ref[:4] + "-01-01",
        end_date=ref,
        source="CVM_ENET",
        source_file="test.zip",
        source_row=2,
        source_csv="test.csv",
    )
    return result | extra


def test_quarter_missing_predecessor_is_not_ytd():
    df = select_periods(pl.DataFrame([row("2023-06-30", 220.0)]), "quarterly")
    assert df["selected_value"][0] is None


def test_reported_quarter_wins_and_has_own_lineage():
    data = [
        row("2023-03-31", 100.0),
        row("2023-06-30", 220.0),
        row("2023-06-30", 121.0, start_date="2023-04-01", source_row=7),
    ]
    df = select_periods(pl.DataFrame(data), "quarterly").filter(pl.col("quarter") == 2)
    assert df["selected_value"][0] == 121
    assert df["reported_quarter_origin"][0]["source_row"] == 7


def test_comparative_never_becomes_current():
    data = [
        row(value=500.0),
        row(
            value=999.0,
            exercise_order="PENÚLTIMO",
            start_date="2022-01-01",
            end_date="2022-12-31",
        ),
    ]
    assert select_periods(pl.DataFrame(data), "annual")["selected_value"].to_list() == [
        500
    ]


def test_document_version_selection_does_not_resurrect_deleted_account():
    data = [
        row(value=100.0, filing_version=1),
        row(value=40.0, filing_version=1, account_code="3.02"),
        row(value=110.0, filing_version=2),
    ]
    result = select_periods(pl.DataFrame(data))
    assert result["account_code"].to_list() == ["3.01"]
    assert result["selected_value"].to_list() == [110]


def test_source_conflicts_excluded_from_analytics():
    data = [
        row(value=100.0, value_conflict=True),
        row(value=101.0, value_conflict=True),
    ]
    assert select_periods(pl.DataFrame(data)).is_empty()


def test_per_share_q4_not_differenced():
    data = [
        row("2023-09-30", 2.0, account_code="3.99.01.01", unit="BRL/share"),
        row(value=3.0, account_code="3.99.01.01", unit="BRL/share"),
    ]
    assert (
        select_periods(pl.DataFrame(data), "quarterly")["selected_value"].null_count()
        == 2
    )


def test_cash_endpoints_not_differenced():
    data = []
    for ref, opening, closing, change in [
        ("2023-03-31", 10.0, 15.0, 5.0),
        ("2023-06-30", 10.0, 21.0, 11.0),
    ]:
        for code, value in [
            ("6.05.01", opening),
            ("6.05.02", closing),
            ("6.05", change),
        ]:
            data.append(row(ref, value, statement_type="DFC_MI", account_code=code))
    data.append(row('2023-06-30',5.0,statement_type='DFC_MI',account_code='6.05',end_date='2023-03-31',exercise_order='PENÚLTIMO'))
    frame = select_periods(pl.DataFrame(data), "quarterly").filter(
        pl.col("quarter") == 2
    )
    values = dict(zip(frame["account_code"], frame["selected_value"]))
    assert values == {"6.05": 6.0, "6.05.01": 15.0, "6.05.02": 21.0}


def test_financial_bank_profile_equity_and_ebit():
    data = [
        row(
            account_code="3.05",
            account_name="Resultado Antes dos Tributos sobre o Lucro",
            value=40.0,
        ),
        row(
            account_code="2.03",
            account_name="Passivo Exigível a Longo Prazo",
            statement_type="BPP",
            value=190.0,
        ),
        row(
            account_code="2.08",
            account_name="Patrimônio Líquido Consolidado",
            statement_type="BPP",
            value=20.0,
        ),
    ]
    frame = select_periods(pl.DataFrame(data))
    metrics = build_metrics(
        frame, yaml.safe_load(mapping_path().read_text(encoding="utf-8"))
    ).row(0, named=True)
    assert metrics["equity"] == 20
    assert metrics["ebit"] is None
    assert metrics["net_debt"] is None
    assert metrics["ebitda"] is None


def test_capex_adds_distinct_assets_not_financial_investments():
    data = [
        row(account_code=c, account_name=n, value=v, statement_type="DFC_MI")
        for c, n, v in [
            ("6.02.01", "Aplicações Financeiras", -90.0),
            ("6.02.03", "Aquisição de Imobilizado", -10.0),
            ("6.02.04", "Aquisição de intangível", -2.0),
            ("6.02.03.01", "Aquisição de Imobilizado máquinas", -4.0),
        ]
    ]
    metrics = build_metrics(
        select_periods(pl.DataFrame(data)),
        yaml.safe_load(mapping_path().read_text(encoding="utf-8")),
    ).row(0, named=True)
    assert metrics["capex"] == -12
    assert metrics["fcf"] is None


def test_formula_rejects_execution_and_propagates_null():
    assert evaluate_formula("x - abs(y)", {"x": 100.0, "y": -20.0}) == 80
    assert evaluate_formula("x + y", {"x": 0.0}) is None
    with pytest.raises(ValueError):
        evaluate_formula("__import__('os').system('echo unsafe')", {})


def test_sql_inputs_never_expand_selection(md):
    svc = ExportService(market_data=md)
    assert md.prices("PETR4' OR 1=1 --").data.is_empty()
    assert svc.export_prices_panel(["PETR4' OR 1=1 --"]).is_empty()
    assert svc.export_prices_panel([]).is_empty()
    with pytest.raises(ValueError):
        svc.export_panel_fundamentals(period_type="ANNUAL' OR 1=1 --")
    with pytest.raises(ValueError):
        md.query("DELETE FROM fundamentals")


def test_secondary_ticker_fundamentals(md):
    p = md.config.storage.silver_dir / "securities.parquet"
    sec = pl.read_parquet(p)
    pl.concat([sec, sec.with_columns(pl.lit("PETR3").alias("ticker"))]).write_parquet(p)
    assert md.fundamentals("PETR3").data["revenue"][0] == 500000
    panel = ExportService(market_data=md).export_panel_fundamentals(["PETR3"])
    assert panel["ticker"].to_list() == ["PETR3"]


def test_asof_cut_applies_to_cash_flow_and_versions(md):
    p = md.config.storage.silver_dir / "financial_statements.parquet"
    data = [
        row(value=100.0, filing_date="2024-02-01"),
        row(value=200.0, filing_date="2024-04-01", filing_version=2),
        row(account_code="6.01", statement_type="DFC_MI", filing_date="2024-03-01"),
    ]
    pl.DataFrame(data).write_parquet(p)
    assert md.income_statement("PETR4", as_of_date="2024-03-01").data[
        "selected_value"
    ].to_list() == [100]
    assert md.cash_flow("PETR4", as_of_date="2024-02-20").data.is_empty()


def test_matrix_no_yoy_across_missing_year(md):
    pl.DataFrame([row("2020-12-31", 100.0), row("2023-12-31", 200.0)]).write_parquet(
        md.config.storage.silver_dir / "financial_statements.parquet"
    )
    matrix = FinancialService(md).get_statement_matrix("PETR4")
    assert matrix["yoy_col"] is None


def test_market_return_independent_of_chart_interval(md):
    source = pl.read_parquet(md.config.storage.silver_dir / "prices_daily.parquet").row(
        0, named=True
    )
    data = [
        source
        | {
            "date": d.strftime("%Y-%m-%d"),
            "open": float(i + 10),
            "high": float(i + 11),
            "low": float(i + 9),
            "close_raw": float(i + 10),
        }
        for i, d in enumerate(pd.bdate_range("2023-01-02", periods=60))
    ]
    pl.DataFrame(data).write_parquet(
        md.config.storage.silver_dir / "prices_daily.parquet"
    )
    results = [
        MarketService(md).get_price_series("PETR4", interval=f)
        for f in ["daily", "weekly", "monthly"]
    ]
    assert len({r["summary"]["period_return_pct"] for r in results}) == 1
    assert results[0]["df"]["sma_21"].iloc[:20].isna().all()
    assert results[2]["df"]["date"].max() <= pd.Timestamp(data[-1]["date"])
    weekly = ExportService(market_data=md).export_prices_panel(
        ["PETR4"], interval="weekly"
    )
    assert "return_weekly" in weekly.columns and "return_daily" not in weekly.columns
    assert len(weekly) < len(data)


def test_price_validation_includes_nulls_and_bounds():
    frame = CotahistParser().parse_lines([make_cotahist_line(preabe=100.0)])
    assert not validate_prices_dataframe(frame).is_valid()
    frame = frame.with_columns(pl.lit(None, dtype=pl.Float64).alias("open"))
    assert validate_prices_dataframe(frame).summary()["missing_values"] == 1
    assert not validate_balance_sheet_equation(pl.DataFrame()).is_valid()


def test_cotahist_strict_fields_and_six_decimal_points():
    frame = CotahistParser().parse_lines(
        [make_cotahist_line(ptoexe=12.123456, fatcot=100)]
    )
    assert frame["strike_price_points"][0] == 12.123456
    assert frame["close_per_unit"][0] == pytest.approx(0.2292)
    with pytest.raises(ValueError):
        CotahistParser().parse_lines([make_cotahist_line()[:241]])
    with pytest.raises(ValueError):
        CotahistParser().parse_lines([make_cotahist_line(data="20230230")])


def test_streaming_parser_matches_small_parser(sample_cotahist_zip, tmp_path):
    out = tmp_path / "quotes.parquet"
    parser = CotahistParser()
    assert parser.parse_to_parquet(sample_cotahist_zip, out, batch_size=2) == 3
    assert (
        pl.read_parquet(out)["close_raw"].to_list()
        == parser.parse(sample_cotahist_zip)["close_raw"].to_list()
    )


def mock_http(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs),
    )


@pytest.mark.parametrize("content", [b"", b"<html>error</html>", b"PK broken zip"])
def test_invalid_download_keeps_valid_previous(monkeypatch, tmp_path, content):
    dest = tmp_path / "source.zip"
    with zipfile.ZipFile(dest, "w") as archive:
        archive.writestr("data.csv", "valid")
    previous = dest.read_bytes()
    mock_http(monkeypatch, lambda req: httpx.Response(200, content=content))
    result = BaseDownloader(retries=1).download_file(
        "https://example.test/source", dest, force=True, is_zip=True
    )
    assert not result.success and dest.read_bytes() == previous
    assert not list(tmp_path.glob("*.partial"))


def test_download_snapshot_and_conditional_refresh(monkeypatch, tmp_path):
    dest = tmp_path / "source.csv"
    dest.write_bytes(b"CNPJ;NAME\n1;old")

    def handler(request):
        return (
            httpx.Response(304)
            if request.headers.get("if-none-match") == "new"
            else httpx.Response(
                200, content=b"CNPJ;NAME\n1;new", headers={"ETag": "new"}
            )
        )

    mock_http(monkeypatch, handler)
    downloader = BaseDownloader(retries=1)
    assert downloader.download_file("https://example.test/data", dest).success
    assert len(list((tmp_path / "history").rglob("source.csv"))) == 1
    assert downloader.download_file("https://example.test/data", dest).already_cached


def test_generation_failure_preserves_pointer(temp_env, monkeypatch):
    from marketdata.pipeline.runner import PipelineRunner
    from marketdata.pipeline.bronze import BronzePipeline

    pointer = temp_env.storage.base_dir / "current.json"
    pointer.write_text('{"generation":"previous"}')
    before = pointer.read_bytes()

    def fail(*args, **kwargs):
        raise ValueError("fixture parse failure")

    monkeypatch.setattr(BronzePipeline, "run_all", fail)
    with pytest.raises(ValueError):
        PipelineRunner(temp_env).rebuild_local()
    assert pointer.read_bytes() == before
    assert not (temp_env.storage.base_dir / "update.lock").exists()


def test_excel_treats_source_formulas_as_text():
    import openpyxl

    content = ExportService.build_multisheet_excel(
        {"Data": pd.DataFrame({"name": ["=1+1"], "value": [0.0]})}
    )
    sheet = openpyxl.load_workbook(io.BytesIO(content)).active
    assert sheet["A2"].data_type == "s"
    assert sheet["B2"].value == 0


def test_hidden_volume_chart_and_missing_bars(monkeypatch):
    import ui.components.charts as charts

    monkeypatch.setattr(charts.st, "plotly_chart", lambda *args, **kwargs: None)
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2023-01-01", periods=2),
            "open": [1.0, 2.0],
            "high": [2.0, 3.0],
            "low": [0.5, 1.5],
            "close_raw": [1.5, 2.5],
            "sma_21": [None, None],
        }
    )
    charts.render_candlestick_chart(frame, "TEST3", show_volume=False, show_sma=True)
    charts.render_statement_evolution_chart(
        ["2022", "2023"], [0.0, None], "Missing is not zero"
    )


def test_document_removed_statement_not_resurrected():
    data = [
        row(value=100.0, filing_version=1, statement_type="BPA", account_code="1"),
        row(value=110.0, filing_version=2),
    ]
    result = select_periods(pl.DataFrame(data))
    assert result["statement_type"].to_list() == ["DRE"]


def test_latest_document_precedes_consolidation_preference(md):
    data = [
        row(value=100.0, filing_version=1, consolidated=True),
        row(value=200.0, filing_version=2, consolidated=False),
    ]
    pl.DataFrame(data).write_parquet(
        md.config.storage.silver_dir / "financial_statements.parquet"
    )
    result = md.income_statement("PETR4").data
    assert result["selected_value"].to_list() == [200]
    assert result["consolidated"].to_list() == [False]


def test_csv_parser_per_share_scale(tmp_path):
    from marketdata.sources.cvm.parser_statements import FinancialStatementsParser

    path = tmp_path / "dfp_cia_aberta_2023.zip"
    content = "CNPJ_CIA;CD_CVM;DT_REFER;VERSAO;CD_CONTA;DS_CONTA;VL_CONTA;ESCALA_MOEDA;MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC\n33.000.167/0001-01;9512;2023-12-31;1;3.99.01.01;Lucro por ação;3.38;MIL;REAL;ÚLTIMO;2023-01-01;2023-12-31\n"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("dfp_cia_aberta_DRE_con_2023.csv", content.encode("latin1"))
    frame = FinancialStatementsParser().parse(path)
    assert frame["value_normalized"][0] == 3.38
    assert frame["unit"][0] == "BRL/share"


def test_temporal_alias_join_refuses_overlaps(temp_env):
    from marketdata.pipeline.silver import SilverPipeline

    dates = ["20200102", "20230102"]
    frame = CotahistParser().parse_lines([make_cotahist_line(data=d) for d in dates])
    bronze = temp_env.storage.bronze_dir / "b3_cotahist"
    bronze.mkdir()
    frame.write_parquet(bronze / "prices.parquet")
    aliases = pl.DataFrame(
        [
            {
                "ticker": "PETR4",
                "company_id": "OLD",
                "security_id": "OLD_PN",
                "start_date": "1990-01-01",
                "end_date": "2021-12-31",
                "isin": None,
            },
            {
                "ticker": "PETR4",
                "company_id": "NEW",
                "security_id": "NEW_PN",
                "start_date": "2022-01-01",
                "end_date": None,
                "isin": None,
            },
        ],
        schema_overrides={"isin": pl.String},
    )
    path = temp_env.storage.silver_dir / "securities.parquet"
    aliases.write_parquet(path)
    result = pl.read_parquet(SilverPipeline(temp_env).build_prices_daily())
    assert result["company_id"].to_list() == ["OLD", "NEW"]
    aliases.with_columns(pl.lit(None, dtype=pl.String).alias("end_date")).write_parquet(
        path
    )
    result = pl.read_parquet(SilverPipeline(temp_env).build_prices_daily())
    assert result["company_id"].to_list() == ["OLD", None]


def test_corporate_action_validation():
    from marketdata.sources.b3.corporate_actions import CorporateActionEvent

    with pytest.raises(ValueError):
        CorporateActionEvent(
            security_id="ISIN_X",
            ticker="TEST3",
            event_type="SPLIT",
            ex_date="2020-01-01",
            adjustment_factor=-5.0,
        )
    event = CorporateActionEvent(
        security_id="ISIN_X",
        ticker="TEST3",
        event_type="SPLIT",
        ex_date="2020-01-01",
        adjustment_factor=5.0,
    )
    assert event.adjustment_factor == 5


@pytest.mark.parametrize("status", [429, 503])
def test_retry_transient_http_status(monkeypatch, tmp_path, status):
    calls = []
    waits = []

    def handler(request):
        calls.append(request)
        return (
            httpx.Response(status)
            if len(calls) == 1
            else httpx.Response(200, content=b"CNPJ;NAME\n1;valid")
        )

    mock_http(monkeypatch, handler)
    monkeypatch.setattr(
        "marketdata.sources.base.time.sleep", lambda duration: waits.append(duration)
    )
    result = BaseDownloader(retries=2).download_file(
        "https://example.test/data", tmp_path / "data.csv"
    )
    assert result.success and len(calls) == 2 and len(waits) == 1


def test_interrupted_download_cannot_publish_partial(monkeypatch, tmp_path):
    class Interrupted(httpx.SyncByteStream):
        def __iter__(self):
            yield b"CNPJ;NAME\n1;partial"
            raise httpx.ReadError("connection interrupted")

    dest = tmp_path / "data.csv"
    dest.write_bytes(b"CNPJ;NAME\n1;original")
    mock_http(monkeypatch, lambda request: httpx.Response(200, stream=Interrupted()))
    result = BaseDownloader(retries=1).download_file(
        "https://example.test/data", dest, force=True
    )
    assert not result.success
    assert dest.read_bytes() == b"CNPJ;NAME\n1;original"
    assert not list(tmp_path.glob("*.partial"))
