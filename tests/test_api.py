"""Integration tests for MarketData public Python API."""

from pathlib import Path
import pytest

from marketdata.api import MarketData


def test_marketdata_api(populated_env, tmp_path: Path):
    cfg = populated_env
    # Create temp config yaml
    cfg_yaml = tmp_path / "test_cfg.yaml"
    cfg_yaml.write_text(
        f"""
storage:
  base_dir: "{str(cfg.storage.base_dir).replace('\\', '/')}"
  raw_dir: "{str(cfg.storage.raw_dir).replace('\\', '/')}"
  bronze_dir: "{str(cfg.storage.bronze_dir).replace('\\', '/')}"
  silver_dir: "{str(cfg.storage.silver_dir).replace('\\', '/')}"
  gold_dir: "{str(cfg.storage.gold_dir).replace('\\', '/')}"
  database_path: "{str(cfg.storage.database_path).replace('\\', '/')}"
  logs_dir: "{str(cfg.storage.logs_dir).replace('\\', '/')}"
"""
    )

    db = MarketData(config_path=cfg_yaml)

    # 1. Test company lookup
    comp = db.company("PETR4")
    assert comp["ticker"] == "PETR4"
    assert comp["corporate_name"] == "PETROLEO BRASILEIRO S.A. PETROBRAS"

    # 2. Test prices
    prices = db.prices("PETR4")
    assert len(prices) == 1
    p_row = prices.data.to_dicts()[0]
    assert p_row["close_raw"] == 22.92
    assert p_row["ticker"] == "PETR4"

    # 3. Test income statement
    dre = db.income_statement("PETR4", frequency="annual")
    assert len(dre) == 1
    assert dre.data.to_dicts()[0]["account_code"] == "3.01"

    # 4. Test balance sheet
    bp = db.balance_sheet("PETR4")
    assert len(bp) == 1
    assert bp.data.to_dicts()[0]["account_code"] == "1"

    # 5. Test cash flow
    fc = db.cash_flow("PETR4")
    assert len(fc) == 1
    assert fc.data.to_dicts()[0]["account_code"] == "6.01"

    # 6. Test fundamentals & ratios
    fund = db.fundamentals("PETR4")
    assert len(fund) == 1
    f_dict = fund.data.to_dicts()[0]
    assert f_dict["revenue"] == 500000.0
    assert f_dict["net_income"] == 120000.0
    assert f_dict["gross_margin"] == 250000.0 / 500000.0  # 0.5
    assert f_dict["roe"] == 120000.0 / 500000.0  # 0.24

    # 7. Test metric
    m = db.metric(["PETR4"], metric="revenue")
    assert len(m) == 1
    assert m.data.to_dicts()[0]["revenue"] == 500000.0

    # 8. Test screen
    screen = db.screen(filters={"roe": ">0.2"})
    assert len(screen) == 1
    assert screen.data.to_dicts()[0]["ticker"] == "PETR4"

    # 9. Test exports
    p_df = prices.to_pandas()
    assert len(p_df) == 1

    csv_out = tmp_path / "prices.csv"
    prices.to_csv(csv_out)
    assert csv_out.exists() and csv_out.stat().st_size > 0

    parquet_out = tmp_path / "prices.parquet"
    prices.to_parquet(parquet_out)
    assert parquet_out.exists() and parquet_out.stat().st_size > 0

    db.close()
