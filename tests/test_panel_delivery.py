import polars as pl
import pytest

from marketdata.services.panel_delivery import build_panel


def fixture(tmp_path, keys_in_run=("2016-03-31", "2016-06-30")):
    old = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2016-03-31", "2016-06-30"],
                        "knowledge_date": ["2016-05-01", "2016-08-01"], "presence": [0.9, 0.95], "revenue_ttm": [None, None]})
    long = pl.DataFrame({"company_id": ["A"] * len(keys_in_run), "reference_date": list(keys_in_run), "variable": ["revenue_ttm"] * len(keys_in_run),
                         "value": [10.0, 12.0][:len(keys_in_run)], "result_available_from": ["2016-09-01", "2016-08-01"][:len(keys_in_run)],
                         "result_known_at_observation_cutoff": [False, True][:len(keys_in_run)],
                         "knowledge_date": ["2016-05-01", "2016-08-01"][:len(keys_in_run)],
                         "accepted_series_source_scopes": [["True"], ["True"]][:len(keys_in_run)]})
    long.write_parquet(tmp_path / "analytical_long.parquet")
    long.select("company_id", "reference_date", "revenue_ttm" if False else pl.col("value").alias("revenue_ttm")).write_parquet(tmp_path / "analytical_wide.parquet")
    cells = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2016-03-31", "2016-06-30"], "variable": ["revenue_ttm"] * 2,
                          "gap_state": ["available"] * 2, "primary_cause": [None, None], "primary_operand": [None, None],
                          "route_class": ["reported"] * 2}, schema_overrides={"primary_cause": pl.String, "primary_operand": pl.String})
    return old, cells


def test_panel_keeps_frozen_columns_takes_run_values_and_flags(tmp_path):
    old, cells = fixture(tmp_path)
    panel, late = build_panel(old, tmp_path, cells)
    assert panel["revenue_ttm"].to_list() == [10.0, 12.0] and panel["presence"].to_list() == [0.9, 0.95]
    # Known 2016-09-01, after the next observation's cutoff (2016-08-01).
    assert panel["knowledge_date_after_next_observation"].to_list() == [True, False]
    assert panel["revenue_ttm__gap"].to_list() == ["available", "available"] and late.height == 1


def test_key_mismatch_fails(tmp_path):
    old, cells = fixture(tmp_path, keys_in_run=("2016-03-31",))
    with pytest.raises(ValueError):
        build_panel(old, tmp_path, cells)
