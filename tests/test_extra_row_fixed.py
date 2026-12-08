"""v12: extra_row_scenarios.fixed_rows adds documented observations with the scenario's return (e.g. Azul 30/09/2025 in v12)."""
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import extra_row_scenarios

KEEP = ["estimation_id", "company_id", "name", "sector", "formation_date", "reference_date", "signal_period", "signal_period_id", "firm_id", "cvm_code",
        "observation_document", "provider_symbol", "entry_date", "exit_date", "primary_exclusion"]


def frame(rows):
    out = pd.DataFrame(rows)
    for c in KEEP:
        if c not in out:
            out[c] = None
    out["x"] = 1.0
    return out


CFG = {"features": [{"name": "x"}], "winsorization": {"by": None}, "feature_sets": {}, "horizon_months": 3}
SAMPLE = frame([{"company_id": "A", "formation_date": "2025-06-30", "reference_date": "2025-03-31", "return_future_pct": 2.0}])
AUDIT = frame([{"company_id": "A", "formation_date": "2025-06-30", "reference_date": "2025-03-31"},
               {"company_id": "B", "formation_date": "2025-09-30", "reference_date": "2025-06-30", "primary_exclusion": "return_suspended"}])


def run(rows):
    spec = {"fixed_rows": [{"label": "incluir_b", "note": "janela suspensa incluída", "rows": rows}]}
    return extra_row_scenarios(spec, AUDIT, SAMPLE, None, [], CFG, {})


def test_fixed_row_enters_only_its_scenario_with_the_fixed_return():
    table, lines = run([{"company_id": "B", "formation_date": "2025-09-30", "return_pct": -92.623}])
    assert table.scenario.tolist() == ["incluir_b"] and table.return_future_pct.tolist() == [-92.623]
    assert lines[0]["observations"] == 2 and lines[0]["added_rows"] == 1 and lines[0]["mean_return_pct"] == pytest.approx((2.0 - 92.623) / 2)


def test_fixed_row_must_exist_in_the_audit_and_be_outside_the_main_sample():
    with pytest.raises(ValueError, match="ausente da auditoria"):
        run([{"company_id": "C", "formation_date": "2025-09-30", "return_pct": 1.0}])
    with pytest.raises(ValueError, match="já na amostra principal"):
        run([{"company_id": "A", "formation_date": "2025-06-30", "return_pct": 1.0}])


def replaced(rows):
    spec = {"replaced_rows": [{"label": "retorno_alternativo", "note": "preço alternativo", "rows": rows}]}
    return extra_row_scenarios(spec, AUDIT, SAMPLE, None, [], CFG, {})


def test_a_replaced_row_keeps_the_main_sample_size_and_moves_the_mean():
    table, lines = replaced([{"company_id": "A", "formation_date": "2025-06-30", "return_pct": 1.5}])
    assert table.return_future_pct.tolist() == [1.5] and table.replaces_main_row.tolist() == [True]
    line = lines[0]
    assert (line["observations"], line["added_rows"], line["replaced_rows"], line["mean_return_pct"]) == (1, 0, 1, 1.5)


def test_a_replaced_row_must_be_in_the_main_sample():
    with pytest.raises(ValueError, match="fora da amostra principal"):
        replaced([{"company_id": "B", "formation_date": "2025-09-30", "return_pct": 1.0}])


def test_without_the_key_the_table_has_no_replacement_column():
    table, lines = run([{"company_id": "B", "formation_date": "2025-09-30", "return_pct": -92.623}])
    assert "replaces_main_row" not in table and "replaced_rows" not in lines[0]


def test_last_trade_exit_takes_the_delisting_returns_in_its_own_scenario(monkeypatch):
    # B1 of 08/12/2026: a main-sample window priced at the last trade (no documented value) is replaced by the assumed return.
    from marketdata.services.preparation import scenarios
    monkeypatch.setattr(scenarios.qf, "delisting_rows", lambda state, audit: audit.iloc[:0])
    sample = SAMPLE.assign(price_source="last_trade_marked")
    spec = {"delisting": {"returns_pct": [], "last_trade_returns_pct": [-100]}}
    table, lines = extra_row_scenarios(spec, AUDIT, sample, pd.DataFrame(), [], CFG, {})
    assert table.scenario.tolist() == ["deslistagem_ultimo_negocio_menos_100"] and table.return_future_pct.tolist() == [-100.0]
    assert (lines[0]["observations"], lines[0]["replaced_rows"], lines[0]["mean_return_pct"]) == (1, 1, -100.0)
    table, lines = extra_row_scenarios(spec, AUDIT, SAMPLE.assign(price_source="b3_cotahist_total_return"), pd.DataFrame(), [], CFG, {})
    assert lines[0]["replaced_rows"] == 0
