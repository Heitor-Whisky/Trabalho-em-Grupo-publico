"""Independent reconciliation of local official raw data, analytical API and GUI services.

Run: python scripts/validate_local_data.py
Writes a small evidence report, never changes source datasets.
"""

from pathlib import Path
import sys
import io
import json
import zipfile
import math

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import polars as pl
from marketdata.api import MarketData
from marketdata.services.financial_service import FinancialService
from marketdata.services.export_service import ExportService
from marketdata.services.market_service import MarketService
from marketdata.validation.prices import validate_prices_parquet
from marketdata.config import load_config


def validate():
    cfg = load_config()
    md = MarketData(config=cfg)
    fin = FinancialService(md)
    export = ExportService(md)
    evidence = {
        "generation": str(cfg.storage.gold_dir.parent),
        "companies": [],
        "quarterly": [],
        "b3": [],
    }
    expected = {
        "PETR4": (511994, 189342, 125166),
        "VALE3": (208066, 65272, 40554),
        "ITUB4": (313221, None, 33877),
        "RADL3": (33973.790, 2080.489, 1087.143),
        "ASAI3": (66503, 3285, 710),
    }
    raw_cache = {}
    for ticker, metrics_expected in expected.items():
        company = md.company(ticker)
        assert company, f"Missing required local sample company: {ticker}"
        fundamental = (
            md.fundamentals(ticker, period_type="ANNUAL")
            .data.filter(pl.col("reference_date") == "2023-12-31")
            .row(0, named=True)
        )
        for name, value in zip(["revenue", "ebit", "net_income"], metrics_expected):
            assert (
                (fundamental[name] is None)
                if value is None
                else math.isclose(fundamental[name], value * 1e6, abs_tol=0.01)
            ), (ticker, name, fundamental[name], value)
        matrix = fin.get_statement_matrix(ticker, "DRE", scale="millions")
        api = md.income_statement(ticker).data.filter(
            pl.col("reference_date") == "2023-12-31"
        )
        observations = []
        codes = ["3.01", "3.05", "3.09" if ticker == "ITUB4" else "3.11"]
        for code in codes:
            record = api.filter(pl.col("account_code") == code).row(0, named=True)
            raw_zip = cfg.storage.raw_dir / "cvm/dfp" / record["source_file"]
            key = (str(raw_zip), record["source_csv"])
            if key not in raw_cache:
                with zipfile.ZipFile(raw_zip) as archive:
                    raw_cache[key] = (
                        archive.read(record["source_csv"]).decode("latin1").splitlines()
                    )
            lines = raw_cache[key]
            original = dict(
                zip(lines[0].split(";"), lines[record["source_row"] - 1].split(";"))
            )
            original_value = float(original["VL_CONTA"].replace(",", "."))
            assert original["CD_CONTA"] == code and original["DT_REFER"] == "2023-12-31"
            factor = 1000 if original["ESCALA_MOEDA"] == "MIL" else 1
            normalized = original_value * factor
            assert normalized == record["selected_value"]
            displayed = float(
                matrix["data"]
                .loc[matrix["data"]["account_code"] == code, "2023"]
                .iloc[0]
            )
            assert math.isclose(displayed, normalized / 1e6, abs_tol=1e-8)
            observations.append(
                {
                    "account_code": code,
                    "account_name": record["account_name"],
                    "reference_date": record["reference_date"],
                    "original_VL_CONTA": original_value,
                    "scale": original["ESCALA_MOEDA"],
                    "version": record["filing_version"],
                    "filing_date": record["filing_date"],
                    "stored_value": record["value_normalized"],
                    "selected_value": record["selected_value"],
                    "presented_millions": displayed,
                    "source_csv": record["source_csv"],
                    "source_row": record["source_row"],
                    "source_sha256": record["source_sha256"],
                }
            )
        exported = export.export_statements_multi([ticker], ["DRE"], 2023, 2023)["DRE"]
        assert (
            exported.loc[exported["account_code"] == "3.01", "selected_value"].iloc[0]
            == fundamental["revenue"]
        )
        bp = md.balance_sheet(ticker).data.filter(
            pl.col("reference_date") == "2023-12-31"
        )
        assets = bp.filter(pl.col("account_code") == "1")["selected_value"][0]
        liabilities_equity = bp.filter(
            (pl.col("statement_type") == "BPP")
            & (pl.col("account_code").str.count_matches(r"\.") == 1)
        )["selected_value"].sum()
        assert math.isclose(assets, liabilities_equity, abs_tol=1), (
            ticker,
            assets,
            liabilities_equity,
        )
        cash = md.cash_flow(ticker).data.filter(
            pl.col("reference_date") == "2023-12-31"
        )
        cash_values = {
            r["account_code"]: r["selected_value"]
            for r in cash.to_dicts()
            if r["account_code"] in ["6.05", "6.05.01", "6.05.02"]
        }
        if len(cash_values) == 3:
            assert math.isclose(
                cash_values["6.05.02"],
                cash_values["6.05.01"] + cash_values["6.05"],
                abs_tol=1,
            ), (ticker, cash_values)
        evidence["companies"].append(
            {
                "ticker": ticker,
                "company_id": company["company_id"],
                "consolidated": fundamental["consolidated"],
                "fundamentals": {
                    k: fundamental[k]
                    for k in [
                        "revenue",
                        "ebit",
                        "net_income",
                        "equity",
                        "cfo",
                        "capex",
                        "fcf",
                    ]
                },
                "lineage": observations,
                "assets": assets,
                "liabilities_plus_equity": liabilities_equity,
                "cash": cash_values,
            }
        )
    q = (
        md.income_statement("PETR4", frequency="quarterly")
        .data.filter(
            (pl.col("account_code") == "3.01") & (pl.col("fiscal_year") == 2023)
        )
        .sort("quarter")
    )
    expected_ytd = [139068, 252908, 377736, 511994]
    expected_quarters = [139068, 113840, 124828, 134258]
    for index, record in enumerate(q.to_dicts()):
        assert record["value_ytd"] == expected_ytd[index] * 1e6
        assert record["selected_value"] == expected_quarters[index] * 1e6
        evidence["quarterly"].append(
            {
                k: record[k]
                for k in [
                    "quarter",
                    "reference_date",
                    "value_ytd",
                    "selected_value",
                    "transformation",
                ]
            }
        )
    assert len(q) == 4
    assert (
        md.income_statement("PETR4", as_of_date="2024-03-24")
        .data.filter(pl.col("reference_date") == "2023-12-31")
        .is_empty()
    )
    evidence["pit"] = (
        "PETR4 FY2023 v2 excluded before filing_date 2024-03-25; absent older versions not invented"
    )
    eps = (
        md.income_statement("ITUB4")
        .data.filter(
            (pl.col("reference_date") == "2023-12-31")
            & (pl.col("account_code") == "3.99.01.02")
        )
        .row(0, named=True)
    )
    assert eps["value_normalized"] == 3.38 and eps["unit"] == "BRL/share"
    evidence["eps_itub4"] = 3.38
    targets = {
        ("PETR4", "2023-01-02"),
        ("PETR4", "2023-06-30"),
        ("VALE3", "2023-01-02"),
        ("VALE3", "2023-12-28"),
    }
    source = cfg.storage.raw_dir / "b3/cotahist/COTAHIST_A2023.ZIP"
    with zipfile.ZipFile(source) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".txt"))
        with archive.open(name) as raw:
            for line_number, line in enumerate(
                io.TextIOWrapper(raw, encoding="latin1"), start=1
            ):
                if line[:2] != "01":
                    continue
                ticker = line[12:24].strip()
                dt = line[2:6] + "-" + line[6:8] + "-" + line[8:10]
                if (ticker, dt) not in targets:
                    continue
                original = {
                    "open": int(line[56:69]) / 100,
                    "high": int(line[69:82]) / 100,
                    "low": int(line[82:95]) / 100,
                    "close_raw": int(line[108:121]) / 100,
                    "quantity": int(line[152:170]),
                    "volume": int(line[170:188]) / 100,
                }
                stored = md.prices(ticker, start=dt, end=dt).data.row(0, named=True)
                assert all(stored[k] == v for k, v in original.items()), (ticker, dt)
                assert stored["source_line"] == line_number
                evidence["b3"].append(
                    {
                        "ticker": ticker,
                        "date": dt,
                        **original,
                        "source_line": line_number,
                    }
                )
    assert len(evidence["b3"]) == len(targets)
    returns = [
        MarketService(md).get_price_series("PETR4", interval=interval)["summary"][
            "period_return_pct"
        ]
        for interval in ["daily", "weekly", "monthly"]
    ]
    assert len(set(returns)) == 1
    evidence["raw_period_return_pct"] = returns[0]
    evidence["price_validation"] = validate_prices_parquet(
        cfg.storage.silver_dir / "prices_daily.parquet"
    ).summary()
    assert evidence["price_validation"]["is_valid"]
    evidence["status"] = "PASS"
    md.close()
    return evidence


if __name__ == "__main__":
    result = validate()
    output = ROOT / "docs/validation_results.json"
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"PASS: five companies, 15 raw-to-GUI financial observations, quarterly reconstruction, BP, cash flow, EPS, PIT, four B3 records. Evidence: {output}"
    )
