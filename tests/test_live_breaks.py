"""Revenue presentation breaks (marketdata/live/breaks.py): the quarter alone of a first ITR version against the difference of the years to date."""
import polars as pl

from marketdata.live import breaks


def _row(document_id, start, end, value, consolidated=True):
    return {"company_id": "H", "document_id": document_id, "document_key": f"H|x|{document_id}", "document_type": "DFP" if document_id.startswith("D") else "ITR",
            "reference_date": end, "statement_type": "DRE", "consolidated": consolidated, "currency": "REAL", "scale": "MIL", "account_code": "3.01",
            "start_date": start, "end_date": end, "exercise_order": "ÚLTIMO", "equity_column": None, "quality_status": "available", "analytic_value": value}


def _documents(rows):
    seen = sorted({(r["document_id"], r["document_type"], r["reference_date"]) for r in rows})
    return pl.DataFrame({"document_id": [s[0] for s in seen], "company_id": ["H"] * len(seen), "document_type": [s[1] for s in seen],
                         "reference_date": [s[2] for s in seen], "filing_version": [2 if s[0].endswith("v2") else 1 for s in seen]})


def test_hapvida_third_quarter_reported_gross_after_two_net_quarters_is_a_break():
    rows = [_row("I1", "2024-01-01", "2024-03-31", 5.0e9),
            _row("I2", "2024-01-01", "2024-06-30", 1.0e10), _row("I2", "2024-04-01", "2024-06-30", 5.0e9),  # net, coherent
            _row("I3", "2024-01-01", "2024-09-30", 2.97e10), _row("I3", "2024-07-01", "2024-09-30", 7.7e9),  # gross year to date: 19.7 bi by difference
            _row("I3", "2024-07-01", "2024-09-30", 7.7e9, consolidated=False), _row("I3", "2024-01-01", "2024-09-30", 2.31e10, consolidated=False),
            _row("I2", "2024-01-01", "2024-06-30", 1.54e10, consolidated=False)]  # the individual scope agrees: 23.1 - 15.4 = 7.7
    found = breaks.presentation_breaks(pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}), _documents(rows))
    assert found.select("company_id", "consolidated", "reference_date").rows() == [("H", True, "2024-09-30")]
    assert found["diferenca"].to_list() == [1.97e10]


def _found(rows, documents=None):
    return breaks.presentation_breaks(pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}), _documents(rows) if documents is None else documents)


def test_a_rounding_gap_is_not_a_break():
    rows = [_row("I1", "2024-01-01", "2024-03-31", 1.0e6), _row("I2", "2024-01-01", "2024-06-30", 2.5e6), _row("I2", "2024-04-01", "2024-06-30", 1.4e6)]  # 7% but R$ 0.1 mi
    assert _found(rows).height == 0


def test_only_the_first_version_proves_a_break():
    first = [_row("J1", "2024-01-01", "2024-06-30", 1.0e10), _row("J2", "2024-01-01", "2024-09-30", 1.6e10), _row("J2", "2024-07-01", "2024-09-30", 6.0e9)]
    later = [_row("J2v2", "2024-01-01", "2024-09-30", 3.0e10), _row("J2v2", "2024-07-01", "2024-09-30", 6.0e9)]  # the restatement disagrees, the first version does not
    assert _found(first + later).height == 0
    assert _found(later + first[:1]).height == 1  # alone, the same numbers are a break


def test_the_guard_lists_each_break_for_each_declared_quarterly_revenue():
    frame = pl.DataFrame({"company_id": ["H"], "consolidated": [True], "reference_date": ["2024-09-30"]})
    g = breaks.guard(frame, "v", ("revenue_quarter",))
    assert g["version"] == "v" and g["breaks"] == [{"quarter": "revenue_quarter", "company_id": "H", "consolidated": True, "reference_date": "2024-09-30"}]


def test_the_preparation_puts_the_breaks_of_the_run_in_both_contracts(tmp_path):
    import json

    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    rows = [_row("I2", "2024-01-01", "2024-06-30", 1.0e10), _row("I3", "2024-01-01", "2024-09-30", 2.97e10), _row("I3", "2024-07-01", "2024-09-30", 7.7e9)]
    pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(run.base / "current_candidate_accounts_v17.parquet")
    _documents(rows).write_parquet(tmp_path / update.DOCUMENTS)
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}, {"quarter": "cfo_quarter", "ttm": "cfo_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    table, cut = {}, []
    receipt = update._revenue_breaks(run, table, cut, inputs)
    assert receipt["quebras"] == 1 and receipt["consolidado"] == 1 and (inputs / "quebras_receita.csv").exists()
    for name in update.CONTRACTS:
        guard = json.loads((inputs / name).read_text("utf8"))["accepted_quarters"]["presentation_break_guard"]
        assert guard["version"].startswith("quebras-receita-") and [b["quarter"] for b in guard["breaks"]] == ["revenue_quarter"]
        assert table[str(run.base / name)] == str(inputs / name) and str(run.base / name) in cut


def test_an_incremental_run_refuses_contracts_with_other_breaks(tmp_path, monkeypatch):
    import json

    import pytest

    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    for label, sha in (("a", "1"), ("b", "2")):
        (tmp_path / f"vivo_{label}").mkdir()
        (tmp_path / f"vivo_{label}" / "preparo.json").write_text(json.dumps({"quebras_receita": {"contratos": {"c.json": {"sha256": sha}}}}), encoding="utf8")
    with pytest.raises(RuntimeError, match="quebras da receita"):
        update.plan_reuse(update.Run("b", tmp_path), update.Run("a", tmp_path))


def test_the_exceptions_need_an_action_and_an_existing_proof(tmp_path):
    import json

    import pytest

    assert breaks.overrides(tmp_path) == []
    (tmp_path / "prova.md").write_text("p", encoding="utf8")
    path = tmp_path / breaks.OVERRIDES
    path.parent.mkdir(parents=True)
    entry = {"company_id": "A", "consolidated": True, "reference_date": "2026-03-31", "action": "keep_sum", "motivo": "m", "proof": "prova.md"}
    path.write_text(json.dumps({"excecoes": [entry]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0]["action"] == "keep_sum"
    proven = entry | {"action": "proven_value", "value": 33412000, "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}
    path.write_text(json.dumps({"excecoes": [proven]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0] == proven_out(proven)
    for change, message in [({"action": "x"}, "ação"), ({"proof": "falta.md"}, "prova ausente"), ({"action": "proven_value"}, "proven_value exige"),
                            ({"action": "proven_value", "value": "x", "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}, "não numérico")]:
        path.write_text(json.dumps({"excecoes": [entry | change]}), encoding="utf8")
        with pytest.raises(ValueError, match=message):
            breaks.overrides(tmp_path)


def proven_out(e):
    return {"company_id": e["company_id"], "consolidated": True, "reference_date": e["reference_date"], "action": "proven_value", "proof": e["proof"],
            "value": "33412000", "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}
