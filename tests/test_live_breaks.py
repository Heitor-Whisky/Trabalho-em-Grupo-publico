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
        restated = json.loads((inputs / update._restated_name(name)).read_text("utf8"))["accepted_quarters"]["presentation_break_guard"]
        assert restated["breaks"] == guard["breaks"] and restated["version"] == guard["version"] + "-reapresentado"
        assert "profit_identity_family" not in json.loads((inputs / name).read_text("utf8"))["accepted_quarters"]
    # the rule of one route for the four profit TTMs (versionado/live/identidade_lucro.json, 08/12/2026) goes into both views when the file exists
    (tmp_path / update.PROFIT_IDENTITY).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.PROFIT_IDENTITY).write_text(json.dumps({"version": "identidade_lucro_teste"}), encoding="utf8")
    (tmp_path / update.ROUTE_CONFLICT).write_text(json.dumps({"version": "conflito_teste"}), encoding="utf8")
    (tmp_path / update.DRE_ROUTE).write_text(json.dumps({"version": "rota_dre_teste"}), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    for name in update.CONTRACTS:
        for target in (inputs / name, inputs / update._restated_name(name)):
            accepted = json.loads(target.read_text("utf8"))["accepted_quarters"]
            assert accepted["profit_identity_family"]["version"] == "identidade_lucro_teste"
            assert accepted["route_conflict_accumulated"]["version"] == "conflito_teste"
            assert accepted["dre_single_route"]["version"] == "rota_dre_teste"
        assert receipt["contratos"][name]["identidade_lucro"] == "identidade_lucro_teste"
        assert receipt["contratos"][name]["conflito_rotas"] == "conflito_teste"
        assert receipt["contratos"][name]["rota_dre"] == "rota_dre_teste"


def _guarded_run(tmp_path, label, contracts, version="v"):
    import json

    from marketdata.live import update

    run = update.Run(label, tmp_path)
    (run.work / "insumos").mkdir(parents=True)
    for name, entries in contracts.items():
        guard = {"version": version, "quarters": ["revenue_quarter"], "breaks": entries.get("breaks", []), "overrides": entries.get("overrides", [])}
        (run.work / "insumos" / name).write_text(json.dumps({"accepted_quarters": {"presentation_break_guard": guard}}), encoding="utf8")
    (run.work / "preparo.json").write_text(json.dumps({"quebras_receita": {"contratos": {n: {"sha256": "x"} for n in contracts}}}), encoding="utf8")
    return run


def test_an_incremental_run_refuses_any_change_in_the_guard(tmp_path, monkeypatch):
    # rodada 2b (01/12/2026): the guard and its version go into ttm_policy_sha256 on every row, so a reused company would keep the earlier hash
    import pytest

    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    brk = {"quarter": "revenue_quarter", "company_id": "A", "consolidated": True, "reference_date": "2024-09-30"}
    keep = {"company_id": "B", "consolidated": True, "reference_date": "2024-03-31", "action": "keep_sum", "proof": "p.md"}
    pit = update.CONTRACTS[0]
    earlier = _guarded_run(tmp_path, "a", {pit: {"breaks": [brk], "overrides": [keep]}})  # before the restated copies: both views read it
    same = _guarded_run(tmp_path, "b", {pit: {"breaks": [brk], "overrides": [keep]}, update._restated_name(pit): {"breaks": [brk], "overrides": [keep]}})
    assert update._guard_companies(same, earlier) == set()
    for label, contracts, version in [("c", {pit: {"breaks": [brk]}}, "v"), ("d", {pit: {"breaks": [brk], "overrides": [keep]}}, "w"),
                                      ("e", {update.CONTRACTS[1]: {"breaks": [brk]}}, "v")]:
        with pytest.raises(RuntimeError, match="quebras da receita"):
            update._guard_companies(_guarded_run(tmp_path, label, contracts, version), earlier)


def test_the_restated_copy_of_a_contract_shares_the_signature_of_the_contract():
    import re

    from marketdata.live import incremental, update

    name = update.CONTRACTS[0]
    assert re.sub(incremental.RESTATED_CONTRACT, r"\1.json", "<rodada>/insumos/" + update._restated_name(name)) == "<rodada>/insumos/" + name


def test_an_exception_for_one_view_leaves_the_other_empty():
    # Hapvida 2024 (30/11/2026): the value proven with the annual known at the date is not the restated view's, whose annual a later DFP corrected
    e = {"company_id": "H", "consolidated": True, "reference_date": "2024-03-31", "action": "proven_value", "proof": "p.md", "value": "1",
         "documents": ["1"], "accounts": ["3.01"], "known_at": "2024-05-21", "visoes": ["pit"]}
    assert breaks.for_view([e], "pit") == [{k: v for k, v in e.items() if k != "visoes"}]
    assert breaks.for_view([e], "reapresentado") == [{"company_id": "H", "consolidated": True, "reference_date": "2024-03-31", "action": "empty", "proof": "p.md"}]
    both = {k: v for k, v in e.items() if k != "visoes"}
    assert breaks.for_view([both], "reapresentado") == [both]
    # 26/12/2026: outra_visao says a person read the other view too, and the value the engine has there goes
    read = e | {"outra_visao": "vazia"}
    assert breaks.for_view([read], "pit") == [both]
    assert breaks.for_view([read], "reapresentado")[0]["withdraw"] is True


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
    path.write_text(json.dumps({"excecoes": [entry | {"action": "empty"}]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0]["withdraw"] is True
    proven = entry | {"action": "proven_value", "value": 33412000, "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}
    path.write_text(json.dumps({"excecoes": [proven]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0] == proven_out(proven)
    path.write_text(json.dumps({"excecoes": [proven | {"visoes": ["pit"]}]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0] == proven_out(proven) | {"visoes": ["pit"]}
    for change, message in [({"action": "x"}, "ação"), ({"proof": "falta.md"}, "prova ausente"), ({"action": "proven_value"}, "proven_value exige"),
                            ({"action": "proven_value", "value": "x", "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}, "não numérico"),
                            ({"outra_visao": "vazia"}, "outra_visao"), ({"visoes": ["pit"], "outra_visao": "x"}, "outra_visao"), ({"visoes": ["x"]}, "visoes"), ({"visoes": []}, "visoes")]:
        path.write_text(json.dumps({"excecoes": [entry | change]}), encoding="utf8")
        with pytest.raises(ValueError, match=message):
            breaks.overrides(tmp_path)
    # 14/12/2026: a proof written under data/ and kept in versionado/ (the PR 89 proof on the PC stopped here)
    moved = tmp_path / "versionado" / "audits" / "r" / "prova.md"
    moved.parent.mkdir(parents=True)
    moved.write_text("p", encoding="utf8")
    path.write_text(json.dumps({"excecoes": [entry | {"proof": "data/audits/r/prova.md"}]}), encoding="utf8")
    assert breaks.overrides(tmp_path)[0]["proof"] == "data/audits/r/prova.md"


def proven_out(e):
    return {"company_id": e["company_id"], "consolidated": True, "reference_date": e["reference_date"], "action": "proven_value", "proof": e["proof"],
            "value": "33412000", "documents": ["1"], "accounts": ["3.01"], "known_at": "2014-11-14"}


def test_a_vintage_finds_the_breaks_again_with_its_new_documents(tmp_path, monkeypatch):
    from marketdata.live import update

    monkeypatch.setattr(update, "curated_rules_guard", lambda run: {})  # its own tests are in test_live_vintage.py
    # rodada 2 (30/11/2026): a vintage prepared from a run with the guard rewrites the contracts from its own inputs, or is refused without the flag
    import json

    import pytest

    from marketdata.live import update, vintage

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    earlier = update.Run("a", tmp_path)
    earlier.configs.mkdir(parents=True)
    old_inputs = earlier.work / "insumos"
    old_inputs.mkdir()
    rows = [_row("I2", "2024-01-01", "2024-06-30", 1.0e10), _row("I3", "2024-01-01", "2024-09-30", 2.97e10), _row("I3", "2024-07-01", "2024-09-30", 7.7e9)]
    accounts, documents = str(old_inputs / "contas.parquet"), str(old_inputs / "documentos.parquet")
    policy = tmp_path / "politica.json"
    policy.write_text(json.dumps({"comparison_allowance": {}}))
    selection = str(tmp_path / "selecao.parquet")
    base = {"comparability_policy": str(policy), "selection": selection, "documents": documents, "stages": [{"name": "current", "accounts": accounts}]}
    earlier.config("run_pit").write_text(json.dumps(base | {"contract": str(old_inputs / update.CONTRACTS[0])}))
    earlier.config("run_restated").write_text(json.dumps(base | {"snapshot_cutoff": "2026-08-24", "contract": str(old_inputs / update.CONTRACTS[1])}))
    (earlier.work / "preparo.json").write_text(json.dumps({"quebras_receita": {"contratos": {update.CONTRACTS[0]: {"sha256": "x"}}}}), encoding="utf8")
    run = update.Run("b", tmp_path)
    run.base.mkdir(parents=True)
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    folder = tmp_path / "safra"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({"baixada_em": "2026-11-20"}))

    def build(root, vintage_folder, runs, controls, allowance, inputs, work):
        work.mkdir()
        pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}).write_parquet(inputs / "contas.parquet")
        _documents(rows).write_parquet(inputs / "documentos.parquet")
        return {"novos": 1, "trocas": {accounts: str(inputs / "contas.parquet"), documents: str(inputs / "documentos.parquet")}}

    monkeypatch.setattr(vintage, "build", build)
    monkeypatch.setattr(update, "_controls", lambda run: tmp_path / "controles.parquet")
    with pytest.raises(ValueError, match="--quebras-receita"):
        update.prepare_vintage("b", folder, "a", tmp_path, minimum_gb=0)
    receipt = update.prepare_vintage("b", folder, "a", tmp_path, minimum_gb=0, revenue_breaks=True)
    assert receipt["quebras_receita"]["quebras"] == 1
    for variant, name in zip(("run_pit", "run_restated"), (update.CONTRACTS[0], update._restated_name(update.CONTRACTS[1]))):
        assert json.loads(run.config(variant).read_text("utf8"))["contract"] == str(run.work / "insumos" / name)
        assert json.loads((run.work / "insumos" / name).read_text("utf8"))["accepted_quarters"]["presentation_break_guard"]["breaks"]
