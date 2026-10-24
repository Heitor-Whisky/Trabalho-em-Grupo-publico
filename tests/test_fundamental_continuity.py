from datetime import date
import hashlib

import polars as pl
import pytest

from marketdata.services.fundamental_continuity import (
    FundamentalContinuity, ContinuityValidationError, execution_signature,
    assert_checkpoint_signature, KEY,
)


def frames(rows):
    """(reference, concept, window, scope, value, optional metadata)."""
    grid, values = [], []
    for reference, concept, window, scope, value, *optional in rows:
        metadata = dict(optional[0] if optional else {})
        key = dict(company_id=metadata.pop("company_id", "0001"),
                   reference_date=reference, concept=concept, window=window, scope=scope)
        for col in ["period_start", "period_end", "series_id", "knowledge_date"]:
            if col in metadata:
                key[col] = metadata.pop(col)
        grid.append(key | {"expected": metadata.pop("expected", True),
                           "is_basic": metadata.pop("is_basic", True)})
        values.append(key | {"value": value} | metadata)
    return pl.from_dicts(grid, infer_schema_length=None), pl.from_dicts(values, infer_schema_length=None)


def run(rows, config=None):
    return FundamentalContinuity(config).evaluate(*frames(rows))


def test_internal_trailing_leading_gaps_and_zero_loss_preserved():
    result = run([(day, "revenue", "quarter", "consolidated", value) for day, value in [
        ("2022-12-31", None), ("2023-03-31", -1.), ("2023-06-30", None),
        ("2023-09-30", 0.), ("2023-12-31", None), ("2024-03-31", None)]])
    s = result.summary.row(0, named=True)
    assert s["available_periods"] == 2
    assert s["leading_gap"] == 1 and s["internal_gap"] == 1 and s["trailing_gap"] == 2
    assert result.cells["value"].to_list() == [None, -1., None, 0., None, None]
    assert result.cells.filter(pl.col("available"))["reference_date"].to_list() == [date(2023,3,31),date(2023,9,30)]


def test_expectations_are_external_and_unknown_is_not_missing():
    result = run([
        ("2023-02-28", "assets", "position", "consolidated", 50.),
        ("2023-06-30", "assets", "position", "consolidated", None, {"expected": None}),
        ("2023-09-30", "assets", "position", "consolidated", None, {"expected": False}),
    ])
    assert result.cells.height == 3  # no invented March/December rows
    assert result.summary["expected_periods"].item() == 1
    assert result.summary["missing"].item() == 0
    assert result.cells["expectation_unresolved"].sum() == 1


def test_identity_segments_do_not_bridge_each_other():
    result = run([
        ("2023-03-31", "assets", "position", "consolidated", 10., {"series_id":"entity_a"}),
        ("2023-06-30", "assets", "position", "consolidated", None, {"series_id":"entity_a"}),
        ("2023-09-30", "assets", "position", "consolidated", 20., {"series_id":"entity_b"}),
    ])
    assert result.cells["internal_gap"].sum() == 0
    assert result.cells["trailing_gap"].sum() == 1


def test_aliases_do_not_inflate_roots_and_no_arbitrary_alias_filling():
    result = run([
        ("2023-03-31", "profit", "quarter", "consolidated", None),
        ("2023-03-31", "profit_alias", "quarter", "consolidated", 8.),
    ], {"aliases":{"profit_alias":"profit"}})
    assert result.cells.height == 1 and not result.cells["available"].item()
    assert result.aliases.height == 2
    assert result.summary["expected_periods"].item() == 1
    with pytest.raises(ContinuityValidationError, match="diretamente"):
        FundamentalContinuity({"aliases":{"a":"b", "b":"c"}})


def test_duplicate_selected_rows_never_choose_one_and_unexpected_rows_preserved():
    grid, values = frames([("2023-03-31", "revenue", "quarter", "consolidated", 1.)])
    with pytest.raises(ContinuityValidationError, match="arbitrária"):
        FundamentalContinuity().evaluate(grid, pl.concat([values, values]))
    extra = values.with_columns(pl.lit("2023-06-30").alias("reference_date"))
    result = FundamentalContinuity().evaluate(grid, pl.concat([values, extra]))
    assert result.cells.height == 1 and result.outside_expected_grid.height == 1


def test_reported_annual_does_not_fill_q4_or_mix_scopes():
    result = run([
        ("2023-12-31", "revenue", "reported", "consolidated", 500., {"period_start":"2023-01-01"}),
        ("2023-12-31", "revenue", "quarter", "consolidated", None, {"period_start":"2023-10-01"}),
        ("2023-12-31", "revenue", "quarter", "individual", 100., {"period_start":"2023-10-01"}),
        ("2023-12-31", "net_income_total", "quarter", "individual", None, {"period_start":"2023-10-01"}),
        ("2023-12-31", "net_income_total", "ttm", "individual", None, {"period_start":"2023-01-01"}),
    ])
    c = result.cells.filter((pl.col("concept") == "revenue") & (pl.col("window") == "quarter") & (pl.col("scope") == "consolidated"))
    assert c["annual_available_quarter_missing"].item()
    assert c["individual_without_consolidated"].item()
    assert c["value"].item() is None
    assert result.cells["revenue_without_net_income"].sum() == 1
    assert result.cells.filter(pl.col("window") == "ttm")["revenue_without_net_income"].item() is False


def test_short_reported_year_not_annual_and_fiscal_position_not_q4():
    result = run([
        ("2023-12-31", "revenue", "reported", "consolidated", 100., {"period_start":"2023-04-01"}),
        ("2023-12-31", "revenue", "quarter", "consolidated", None, {"period_start":"2023-10-01"}),
        ("2023-02-28", "assets", "position", "consolidated", None),
        ("2024-02-29", "assets", "position", "consolidated", None),
    ])
    assert result.cells["annual_available_quarter_missing"].sum() == 0
    assert result.cells["recurring_missing_q4"].sum() == 0


def test_recurring_q4_and_whole_period_without_basics_not_indicator_gap():
    result = run([
        ("2022-12-31", "revenue", "quarter", "consolidated", None),
        ("2023-12-31", "revenue", "quarter", "consolidated", None),
        ("2023-12-31", "assets", "position", "consolidated", 20.),
        ("2023-12-31", "roic", "ttm", "consolidated", None, {"is_basic":False}),
    ])
    assert result.cells["recurring_missing_q4"].sum() == 2
    assert result.cells.filter(pl.col("reference_date") == date(2022,12,31))["whole_period_without_basics"].all()
    assert not result.cells.filter(pl.col("reference_date") == date(2023,12,31))["whole_period_without_basics"].any()


def test_published_validity_not_inferred_and_later_evidence_cannot_pass():
    extra = dict(knowledge_date="2023-05-01", published_valid=True, published_same_window=True,
                 published_evidence="CVM protocol 1 page 2", published_available_at="2023-04-30")
    base = [("2023-03-31", "profit", "quarter", "consolidated", None, extra)]
    valid = run(base)
    assert valid.cells["published_missing_from_product"].item()
    late = run([(a,b,c,d,e,extra | {"published_available_at":"2023-05-02"}) for a,b,c,d,e,_ in base])
    assert not late.cells["published_usable"].item()
    unproven = run([(a,b,c,d,e,extra | {"published_valid":None}) for a,b,c,d,e,_ in base])
    assert not unproven.cells["published_usable"].item()
    no_locator = run([(a,b,c,d,e,extra | {"published_evidence":None}) for a,b,c,d,e,_ in base])
    assert not no_locator.cells["published_usable"].item()


def test_exact_cut_and_window_prevent_cross_matches():
    g, v = frames([("2023-06-30", "profit", "quarter", "consolidated", 9.,
                    {"period_start":"2023-04-01", "knowledge_date":"2023-08-01"})])
    v = v.with_columns(pl.lit("2023-09-01").alias("knowledge_date"))
    r = FundamentalContinuity().evaluate(g, v)
    assert not r.cells["available"].item() and r.outside_expected_grid.height == 1


def test_coverage_gate_requires_specific_reason_and_family_wide_completion():
    rows = [(d,"profit","quarter","consolidated",1.) for d in ["2023-03-31","2023-06-30","2023-09-30"]]
    before = run(rows)
    after = run([rows[0], rows[1][:4] + (None, {"reason_code":"inconclusivo"}), rows[2]])
    issues = FundamentalContinuity.compare(before, after)
    assert "new_continuity_gap_without_specific_diagnosis" in issues["failure"].to_list()
    with pytest.raises(ContinuityValidationError, match="Falhas de cobertura"):
        FundamentalContinuity.assert_acceptance(issues)
    specific = {"reason_code":"published_conflicting_values", "explanation":"Mesma conta/janela/protocolo contém dois valores",
                "evidence_locator":"CVM 123 member DRE rows 21 and 23"}
    legitimate = run([rows[0], rows[1][:4] + (None, specific), rows[2]])
    assert FundamentalContinuity.compare(before, legitimate).is_empty()
    family = before.cells.select(KEY).with_columns(pl.lit("mapping_missing").alias("family_id"), pl.lit("available").alias("expected_outcome"))
    issues = FundamentalContinuity.compare(before, legitimate, family)
    assert issues["failure"].to_list() == ["family_application_incomplete"]


def test_checkpoint_changes_code_config_input_and_missing_signature_rejected():
    sha = lambda x: hashlib.sha256(x.encode()).hexdigest()
    args = dict(config={"policy":"B"}, code_hashes={"engine":sha("v1")}, input_hashes={"raw":sha("raw")})
    current = execution_signature(**args)
    assert_checkpoint_signature(current, current)
    variants = [args | {"config":{"policy":"A"}}, args | {"code_hashes":{"engine":sha("v2")}},
                args | {"input_hashes":{"raw":sha("other")}}]
    for changed in variants:
        with pytest.raises(ContinuityValidationError, match="Checkpoint incompatível"):
            assert_checkpoint_signature(current, execution_signature(**changed))
    with pytest.raises(ContinuityValidationError):
        assert_checkpoint_signature(None, current)
    with pytest.raises(ContinuityValidationError, match="SHA-256"):
        execution_signature(config={}, code_hashes={"x":"path.py"}, input_hashes={"x":sha("a")})


def test_booleans_and_identifiers_not_silently_coerced():
    g, v = frames([("2023-03-31", "profit", "quarter", "consolidated", 0.)])
    with pytest.raises(ContinuityValidationError, match="booleano"):
        FundamentalContinuity().evaluate(g.with_columns(pl.lit("FALSE").alias("expected")), v)
    with pytest.raises(ContinuityValidationError, match="texto"):
        FundamentalContinuity().evaluate(g.with_columns(pl.lit(1).alias("company_id")), v)


def test_whole_observation_missing_from_values_still_audited():
    g, v = frames([
        ("2023-03-31", "assets", "position", "consolidated", 1.),
        ("2023-06-30", "assets", "position", "consolidated", 2.),
        ("2023-09-30", "assets", "position", "consolidated", 3.),
    ])
    after = FundamentalContinuity().evaluate(g, v.filter(pl.col("reference_date") != "2023-06-30"))
    middle = after.cells.filter(pl.col("reference_date") == date(2023,6,30))
    assert middle["whole_period_without_basics"].item()
    assert middle["internal_gap"].item() and not middle["value_row_present"].item()
    empty = FundamentalContinuity().evaluate(g, v.head(0))
    assert empty.cells.height == 3 and empty.cells["never_available"].all()


def test_new_gap_from_extended_external_grid_requires_localized_cause():
    before = run([("2023-03-31", "assets", "position", "consolidated", 1.)])
    after = run([
        ("2023-03-31", "assets", "position", "consolidated", 1.),
        ("2023-06-30", "assets", "position", "consolidated", None),
    ])
    issues = FundamentalContinuity.compare(before, after)
    assert issues["failure"].to_list() == ["new_continuity_gap_without_specific_diagnosis"]


def configured_files(tmp_path):
    import json
    g, v = frames([
        ("2023-03-31", "assets", "position", "consolidated", -10.),
        ("2023-06-30", "assets", "position", "consolidated", None),
        ("2023-09-30", "assets", "position", "consolidated", 0.),
    ])
    g.write_parquet(tmp_path / "grid.parquet")
    v.write_parquet(tmp_path / "values.parquet")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"expected":"grid.parquet", "values":"values.parquet"}), encoding="utf8")
    return config


def test_configured_export_resume_integrity_and_old_checkpoint_rejected(tmp_path):
    import json
    from marketdata.services.fundamental_continuity import run_configured
    config = configured_files(tmp_path)
    output = tmp_path / "output"
    result = run_configured(config, output)
    repeated = run_configured(config, output)
    assert result == repeated and result["files"]["cells.parquet"]["rows"] == 3
    assert pl.read_parquet(output / "cells.parquet")["value"].to_list() == [-10., None, 0.]
    assert (output / "summary.csv").is_file()
    # A partial checkpoint with valid table receipts is reusable, with no new
    # rows or concatenation. A content change is never silently accepted.
    marker = output / "manifest.json"
    manifest = json.loads(marker.read_text(encoding="utf8"))
    manifest["state"] = "running"
    marker.write_text(json.dumps(manifest), encoding="utf8")
    assert run_configured(config, output)["state"] == "complete"
    (output / "cells.parquet").write_bytes(b"corrupt")
    with pytest.raises(ContinuityValidationError, match="Saída alterada"):
        run_configured(config, output)
    another = tmp_path / "another"
    run_configured(config, another)
    settings = json.loads(config.read_text())
    settings["service"] = {"recurring_q4_minimum":3}
    config.write_text(json.dumps(settings), encoding="utf8")
    with pytest.raises(ContinuityValidationError, match="Checkpoint incompatível"):
        run_configured(config, another)


def test_cli_uses_configured_service_and_exports_numeric_values(tmp_path, monkeypatch, capsys):
    import json
    import sys
    from marketdata.cli import main
    config = configured_files(tmp_path)
    output = tmp_path / "cli"
    monkeypatch.setattr(sys, "argv", ["marketdata", "audit-continuity", str(config), str(output)])
    main()
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["state"] == "complete" and manifest["files"]["cells.parquet"]["rows"] == 3
    assert pl.read_parquet(output / "cells.parquet")["company_id"].to_list() == ["0001"] * 3


def test_ui_uses_same_service_and_invalidates_changed_configuration(tmp_path, inline_jobs):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    config = configured_files(tmp_path)
    output = tmp_path / "ui"
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "ui/app.py"), default_timeout=30).run()
    at.switch_page("app_pages/10_derivados.py").run()
    at.text_input(key="continuity_config").set_value(str(config))
    at.text_input(key="continuity_output").set_value(str(output)).run()
    at.button(key="continuity_run").click().run()
    assert not at.exception and inline_jobs[0][0] == "audit-continuity"
    import json
    assert json.loads((output / "manifest.json").read_text(encoding="utf8"))["files"]["cells.parquet"]["rows"] == 3
    assert len(at.get("download_button")) == 2
    at.text_input(key="continuity_output").set_value(str(tmp_path / "changed")).run()
    assert not at.exception and len(at.get("download_button")) == 0
