"""A vintage becomes the inputs of a run. The proof against v17 is versionado/audits/atualizacao_20261031/conferir_safra.py and conferir_safra_piloto.py."""
import json
from pathlib import Path
from decimal import Decimal

import polars as pl
import pytest

from marketdata.live import incremental, ingest, update, vintage
from marketdata.services.accounting_controls import SELECTORS as SELECTORS_OF_A_RULE
from marketdata.utils.files import compute_file_sha256

VALIDATED_RULES = ingest.validated_rules


@pytest.fixture(autouse=True)
def rules_of_these_tests(monkeypatch):
    """The rules here have only the fields the fake controls read; the validation of the whole catalog has its own test."""
    monkeypatch.setattr(ingest, "validated_rules", lambda catalog: None)


def treated(**over):
    row = {"canonical_id": "a", "company_id": "A", "account_code": "9.99", "applied_rule_ids": [], "control_restrictions": [], "control_warnings": [], "quality_status": "available", "raw_quality_status": "available",
           "analytic_value": Decimal("1"), "raw_analytic_value": Decimal("1"), "treatment_timeline": '[{"available_date": "2026-08-01"}]'}
    return pl.DataFrame([row | over], schema_overrides={"applied_rule_ids": pl.List(pl.String), "control_restrictions": pl.List(pl.String), "control_warnings": pl.List(pl.String), "analytic_value": pl.Decimal(38, 10), "raw_analytic_value": pl.Decimal(38, 10)})


def kept(frame):
    return frame.filter(vintage.kept_controls()).height == 1


def test_a_row_no_control_touched_stays_out_unless_it_is_an_equation_account():
    assert not kept(treated())
    assert kept(treated(account_code="3.01"))
    assert kept(treated(account_code="2.03.04"))


@pytest.mark.parametrize("over", [{"applied_rule_ids": ["regra"]}, {"control_restrictions": ["x"]}, {"control_warnings": ["x"]}, {"quality_status": "restricted"}, {"analytic_value": Decimal("1000")}, {"analytic_value": None},
                                  {"treatment_timeline": '[{"available_date": "2026-08-01"}, {"available_date": "2026-09-01"}]'}])
def test_a_row_a_control_touched_stays_in_whatever_the_account(over):
    assert kept(treated(**over))


def test_controls_keep_the_earlier_rows_and_refuse_a_repeated_row(tmp_path, monkeypatch):
    columns = ["canonical_id", "company_id", "raw_analytic_value", "raw_quality_status", "treatment_timeline"]
    source, target = tmp_path / "antes.parquet", tmp_path / "depois.parquet"
    treated(canonical_id="z", account_code="3.01").select(columns).write_parquet(source)
    frames = {"itr_2026": pl.DataFrame({"document_id": [1]})}
    monkeypatch.setattr(ingest, "accounting_controls", lambda *a: pl.concat([treated(canonical_id="b", account_code="3.01"), treated(canonical_id="c")]))
    assert vintage.appended_controls(source, frames, {}, {}, {}, target) == {"antes": 1, "depois": 2}
    assert pl.read_parquet(target)["canonical_id"].to_list() == ["b", "z"]
    monkeypatch.setattr(ingest, "accounting_controls", lambda *a: treated(canonical_id="z", account_code="3.01"))
    with pytest.raises(ValueError, match="repetidas"):
        vintage.appended_controls(source, frames, {}, {}, {}, target)


def test_curated_rules_add_to_the_catalog_and_never_replace(tmp_path, monkeypatch):
    monkeypatch.setattr(vintage, "CATALOG", vintage.Path("v17.json"))
    (tmp_path / "v17.json").write_text(json.dumps({"version": "v8", "rules": [{"rule_id": "A"}]}), encoding="utf8")
    assert vintage.release_catalog(tmp_path) == {"version": "v8", "rules": [{"rule_id": "A"}]}
    (tmp_path / vintage.LIVE_RULES).parent.mkdir(parents=True)
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [{"rule_id": "B", "review_status": "approved"}]}), encoding="utf8")
    assert vintage.release_catalog(tmp_path) == {"version": "v8", "rules": [{"rule_id": "A"}, {"rule_id": "B", "review_status": "approved"}]}
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [{"rule_id": "A"}]}), encoding="utf8")
    with pytest.raises(ValueError, match="id de outra regra"):
        vintage.release_catalog(tmp_path)


def test_the_curated_rules_of_the_live_updates_are_approved_rules_with_their_proof():
    from marketdata.services.accounting_controls import AccountingControls
    root = vintage.Path(__file__).resolve().parents[1]
    rules = json.loads((root / vintage.LIVE_RULES).read_text("utf8"))["rules"]
    assert rules and all(r["review_status"] == "approved" and r["source_sha256"] and r["evidence_available_date"] and r["reason"] for r in rules)
    controls = AccountingControls({"rules": rules}, dict(ingest.CONTROL_RULES))  # the v17 catalog (218 MB) is not in git; release_catalog's merge is tested above
    assert sum(len(v) for v in controls.rules_by_key.values()) == len(rules)


def test_documents_refuse_a_document_already_there(tmp_path):
    source, target = tmp_path / "antes.parquet", tmp_path / "depois.parquet"
    pl.DataFrame({"document_key": ["a"], "v": [1]}).write_parquet(source)
    assert vintage.appended_documents(source, pl.DataFrame({"document_key": ["b"], "v": [2]}), target) == {"antes": 1, "depois": 2}
    with pytest.raises(ValueError, match="repetido"):
        vintage.appended_documents(source, pl.DataFrame({"document_key": ["a"], "v": [2]}), target)


def test_new_documents_are_written_in_the_same_order_whatever_the_order_they_came_in(tmp_path):
    source = tmp_path / "antes.parquet"
    pl.DataFrame({"document_key": ["m"], "v": [1]}).write_parquet(source)
    added = pl.DataFrame({"document_key": ["d", "b", "c"], "v": [2, 3, 4]})
    made = []
    for seed in range(4):
        target = tmp_path / f"depois{seed}.parquet"
        vintage.appended_documents(source, added.sample(fraction=1.0, shuffle=True, seed=seed), target)
        made.append(compute_file_sha256(target))
    assert len(set(made)) == 1
    assert pl.read_parquet(tmp_path / "depois0.parquet")["document_key"].to_list() == ["m", "b", "c", "d"]


def test_a_file_different_from_the_recorded_one_stops_the_vintage(tmp_path):
    (tmp_path / "itr").mkdir()
    path = tmp_path / "itr/itr_cia_aberta_2026.zip"
    path.write_bytes(b"baixado")
    (tmp_path / "manifest.json").write_text(json.dumps({"arquivos": {"itr/itr_cia_aberta_2026.zip": compute_file_sha256(path)}}))
    assert vintage.archives(tmp_path) == [("itr", 2026, path)]
    path.write_bytes(b"outro")
    with pytest.raises(ValueError, match="diferente"):
        vintage.archives(tmp_path)


def signature(tmp_path, cutoff):
    work = tmp_path / "rodada/configs"
    work.mkdir(parents=True, exist_ok=True)
    config = work / "run_restated.json"
    config.write_text(json.dumps({"snapshot_cutoff": cutoff, "workers": 2}))
    return incremental.shared_signature([str(config)])


def test_the_restated_cutoff_stays_out_of_the_shared_signature(tmp_path):
    first, second = signature(tmp_path, "2026-08-24"), signature(tmp_path, "2026-11-20")
    assert first["configuracoes"] == second["configuracoes"]
    assert first[incremental.RESTATED_CUTOFF] == ["2026-08-24"] and second[incremental.RESTATED_CUTOFF] == ["2026-11-20"]


def plan(tmp_path, monkeypatch, before, now):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run, earlier = update.Run("b", tmp_path), update.Run("a", tmp_path)
    earlier.work.mkdir()
    run.configs.mkdir(parents=True)
    selection = tmp_path / "selecao.parquet"
    pl.DataFrame({"company_id": ["A", "B"]}).write_parquet(selection)
    run.config("run_pit").write_text(json.dumps({"selection": str(selection)}))
    frame = pl.DataFrame({"company_id": ["A", "B"], "fonte": ["x", "x"], "assinatura": ["1", "2"]})
    frame.write_parquet(earlier.work / incremental.COMPANY_SIGNATURES)
    (earlier.work / incremental.SHARED_SIGNATURE).write_text(json.dumps(before))
    monkeypatch.setattr(update, "signatures", lambda r: {"assinaturas": frame, "compartilhada": now})
    return update.plan_reuse(run, earlier)


def test_a_moved_cutoff_keeps_the_reuse_and_marks_the_restated_steps(tmp_path, monkeypatch):
    shared = {"arquivos": {}, "codigo": {}, "configuracoes": "c"}
    result = plan(tmp_path, monkeypatch, shared | {incremental.RESTATED_CUTOFF: ["2026-08-24"]}, shared | {incremental.RESTATED_CUTOFF: ["2026-11-20"]})
    assert result["reapresentado_inteiro"] and result["reaproveitadas"] == 2


def test_the_same_cutoff_reuses_the_restated_steps_too(tmp_path, monkeypatch):
    shared = {"arquivos": {}, "codigo": {}, "configuracoes": "c", incremental.RESTATED_CUTOFF: ["2026-08-24"]}
    assert not plan(tmp_path, monkeypatch, shared, shared)["reapresentado_inteiro"]


def test_restated_steps_lose_the_earlier_run_only_when_the_cutoff_moved(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "curated_rules_guard", lambda run: {})  # its own tests are in test_live_vintage.py
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run, earlier = update.Run("b", tmp_path), update.Run("a", tmp_path)
    run.work.mkdir()
    used = {}
    monkeypatch.setattr(update, "_command", lambda r, kind, config, workers, log, step, source: used.__setitem__(step, source) or ["x"])
    monkeypatch.setattr(update.subprocess, "run", lambda *a, **k: type("Done", (), {"returncode": 0}))
    monkeypatch.setattr(update, "plan_reuse", lambda r, e: {"reapresentado_inteiro": True, "lista_mudaram": []})
    checked = []
    monkeypatch.setattr(update, "single_ttm_policy", lambda r: checked.append(r) or {})
    update.execute("b", root=tmp_path, after="a")
    assert checked == [run]  # an incremental run ends by checking one ttm_policy_sha256 per view
    assert used["pit_regeneracao"] == earlier and used["pit_reintegracao"] == earlier
    assert used["restated_regeneracao"] is None and used["restated_reintegracao"] is None


def earlier_for_vintage(tmp_path, monkeypatch, cutoff="2026-08-24"):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    earlier = update.Run("a", tmp_path)
    earlier.configs.mkdir(parents=True)
    policy = tmp_path / "politica.json"
    policy.write_text(json.dumps({"comparison_allowance": {"x": 1}}))
    accounts = str(earlier.work / "insumos/contas.parquet")
    selection = str(tmp_path / "selecao_anterior.parquet")
    earlier.config("run_pit").write_text(json.dumps({"comparability_policy": str(policy), "output": str(earlier.work / "pit"), "selection": selection, "stages": [{"accounts": accounts}]}))
    earlier.config("run_restated").write_text(json.dumps({"comparability_policy": str(policy), "snapshot_cutoff": cutoff, "selection": selection, "stages": [{"accounts": accounts}]}))
    (earlier.configs / "basic_config_v17.json").write_text(json.dumps({"account_controls": str(tmp_path / "controles.parquet")}))
    folder = tmp_path / "safra"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({"baixada_em": "2026-11-20", "arquivos": {}}))
    return earlier, folder, accounts


def test_a_vintage_moves_the_cutoff_and_the_paths_and_leaves_the_earlier_run_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "curated_rules_guard", lambda run: {})  # its own tests are in test_live_vintage.py
    earlier, folder, accounts = earlier_for_vintage(tmp_path, monkeypatch)
    before = earlier.config("run_restated").read_text("utf8")
    seen = {}

    def build(root, vintage_folder, runs, controls, allowance, inputs, work):
        seen.update(controls=controls, allowance=allowance)
        work.mkdir()
        return {"novos": 2, "trocas": {accounts: str(inputs / "contas.parquet"), str(controls): str(inputs / "controles.parquet")}}

    monkeypatch.setattr(vintage, "build", build)
    receipt = update.prepare_vintage("b", folder, "a", tmp_path, minimum_gb=0)
    run = update.Run("b", tmp_path)
    restated = json.loads(run.config("run_restated").read_text("utf8"))
    assert restated["snapshot_cutoff"] == "2026-11-20" and restated["stages"][0]["accounts"] == str(run.work / "insumos/contas.parquet")
    assert json.loads(run.config("run_pit").read_text("utf8"))["output"] == str(run.work / "pit")
    assert json.loads((run.configs / "basic_config_v17.json").read_text("utf8"))["account_controls"] == str(run.work / "insumos/controles.parquet")
    assert seen["allowance"] == {"x": 1} and receipt["corte_reapresentado"] == "2026-11-20" and "trocas" not in receipt
    assert earlier.config("run_restated").read_text("utf8") == before and not (run.work / "trabalho").exists()
    current = str((tmp_path / vintage.ingest.SELECTION).resolve())  # the selection all companies share goes to the run, so a new company enters
    assert restated["selection"] == current and receipt["selecao"]["depois"] == current


def test_a_vintage_older_than_the_cutoff_is_refused(tmp_path, monkeypatch):
    _, folder, _ = earlier_for_vintage(tmp_path, monkeypatch, cutoff="2026-12-01")
    with pytest.raises(ValueError, match="anterior"):
        update.prepare_vintage("b", folder, "a", tmp_path, minimum_gb=0)
    assert not update.Run("b", tmp_path).work.exists()


def test_a_new_input_no_configuration_reads_stops_the_preparation(tmp_path, monkeypatch):
    earlier, folder, accounts = earlier_for_vintage(tmp_path, monkeypatch)

    def build(root, vintage_folder, runs, controls, allowance, inputs, work):
        return {"novos": 1, "trocas": {accounts: str(inputs / "contas.parquet"), "C:/ninguem/le.parquet": str(inputs / "le.parquet")}}

    monkeypatch.setattr(vintage, "build", build)
    with pytest.raises(ValueError, match="nenhuma configuração"):
        update.prepare_vintage("b", folder, "a", tmp_path, minimum_gb=0)


def test_a_new_selection_asks_for_the_free_disk_of_a_full_run(tmp_path, monkeypatch):
    _, folder, _ = earlier_for_vintage(tmp_path, monkeypatch)  # the earlier run read another selection, so this run must be whole
    monkeypatch.setattr(update.shutil, "disk_usage", lambda path: type("Usage", (), {"free": 40e9})())
    with pytest.raises(RuntimeError, match=f"pede {update.MIN_FREE_GB} GB"):
        update.prepare_vintage("b", folder, "a", tmp_path)
    assert not update.Run("b", tmp_path).work.exists()


# curated rules on documents the earlier run already has (brecha das PENDENCIAS, 11/12/2026: the 16 rules of the 004448 in the ITR 3T26)

def curated(rule_id, canonical_id="r1", document_id="162721", version=1, **over):
    return {"rule_id": rule_id, "match": {"document_id": document_id, "filing_version": version, "canonical_id": canonical_id}, "action": "restrict", "review_status": "approved"} | over


def fake_controls(frame, catalog, basic_config, allowance, live=None):
    """The engine's controls in small: a rule of the catalog that selects a row restricts it, from the evidence date on."""
    rules = {r["match"]["canonical_id"]: r for r in catalog["rules"] if "match" in r}
    out = []
    for row in frame.iter_rows(named=True):
        rule = rules.get(row["canonical_id"])
        value = None if rule else row["raw_analytic_value"]
        steps = [{"available_date": "2026-11-16", "applied_rule_ids": [rule["rule_id"]] if rule else []}]
        out.append(treated(canonical_id=row["canonical_id"], account_code="3.01", raw_analytic_value=row["raw_analytic_value"], analytic_value=value,
                           quality_status="documentary_restriction" if rule else "available", applied_rule_ids=[rule["rule_id"]] if rule else [],
                           control_restrictions=["documentary_restriction"] if rule else [], treatment_timeline=json.dumps(steps)))
    return pl.concat(out)


def document_rows(values=(Decimal("5"), Decimal("7"))):
    return pl.DataFrame({"canonical_id": ["r1", "r2"], "document_id": ["162721", "162721"], "filing_version": [1, 1], "raw_analytic_value": list(values)},
                        schema_overrides={"raw_analytic_value": pl.Decimal(38, 10)})


FILE_COLUMNS = ["canonical_id", "company_id", "raw_analytic_value", "raw_quality_status", "treatment_timeline"]  # the five columns of a run's controls file (R1, 11/12/2026)


def controls_with(rules, other=True):
    frame = fake_controls(document_rows(), {"rules": rules}, {}, {})
    return (pl.concat([frame, treated(canonical_id="z", account_code="3.01")]) if other else frame).select(FILE_COLUMNS)


def rule_ids(frame, canonical_id):
    return vintage._ids_in(frame.filter(pl.col("canonical_id") == canonical_id))


KEY = ("162721", 1)


def test_documents_of_the_earlier_run_are_examined_by_their_rules_and_the_ledger():
    rule = curated("N")
    known = {KEY, ("999", 1)}
    assert vintage.stale_documents([rule], None, known) == [KEY]
    assert vintage.stale_documents([rule], [rule], known) == []
    assert vintage.stale_documents([rule | {"reason": "outra"}], [rule], known) == [KEY]
    assert vintage.stale_documents([], [rule], known) == [KEY]  # a rule taken out undoes itself
    assert vintage.stale_documents([curated("N", document_id="555")], None, known) == []  # a document that has not arrived waits for its vintage


def test_a_new_rule_on_a_document_of_the_earlier_run_redoes_its_controls(monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    old, rule = controls_with([]), curated("N")
    out, receipt = vintage.refreshed_controls(old, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt == {"162721 v1": {"estado": "refeito", "linhas": {"antes": 2, "depois": 2}, "regras": ["N"]}}
    assert rule_ids(out, "r1") == {"N"} and "applied_rule_ids" not in out.columns
    assert out.filter(pl.col("canonical_id") != "r1").equals(old.filter(pl.col("canonical_id") != "r1").sort("canonical_id"))
    again, receipt = vintage.refreshed_controls(out, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["estado"] == "em_dia" and again.equals(out)


def test_a_vintage_that_does_not_give_back_the_controls_stops(monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    rule = curated("N")
    with pytest.raises(RuntimeError, match="não devolvem"):
        vintage.refreshed_controls(controls_with([]), {KEY: document_rows((Decimal("5"), Decimal("8")))}, {"rules": [rule]}, [rule], None, {}, {})


def old_with(step: dict):
    """The controls of the earlier run with ``step`` merged into the timeline of r2, a row the new rule does not reach."""
    changed = json.dumps([{"available_date": "2026-11-16", "applied_rule_ids": []} | step])
    return controls_with([]).with_columns(pl.when(pl.col("canonical_id") == "r2").then(pl.lit(changed)).otherwise(pl.col("treatment_timeline")).alias("treatment_timeline"))


def test_a_document_that_differs_only_in_a_warning_the_engine_does_not_read_is_done_again(monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    rule = curated("N")
    out, receipt = vintage.refreshed_controls(old_with({"control_warnings": ["aviso"]}), {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["estado"] == "refeito"
    assert receipt["162721 v1"]["so_aviso_diferente"] == [{"canonical_id": "r2", "antes": [["aviso"]], "refeito": [[]]}]
    assert rule_ids(out, "r1") == {"N"} and "aviso" not in out.filter(pl.col("canonical_id") == "r2")["treatment_timeline"][0]
    for step in ({"control_warnings": sorted(vintage.ENGINE_WARNINGS)}, {"analytic_value": "9"}, {"control_restrictions": ["x"]}, {"available_date": "2026-11-17"}):
        with pytest.raises(RuntimeError, match="não devolvem"):  # what the engine reads must come back as it was
            vintage.refreshed_controls(old_with(step), {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})


def with_steps(*extras):
    """fake_controls with one more step per item of ``extras`` in every history, each one the first step with the item merged into it."""
    def controls(frame, catalog, basic_config, allowance, live=None):
        out = fake_controls(frame, catalog, basic_config, allowance, live)
        steps = [json.loads(x) for x in out["treatment_timeline"]]
        later = [[s[0] | {"available_date": f"2026-12-0{n}"} | extra for n, extra in enumerate(extras, 1)] for s in steps]
        return out.with_columns(pl.Series("treatment_timeline", [json.dumps(s + more) for s, more in zip(steps, later)]))
    return controls


def test_a_step_that_only_repeats_the_one_before_does_not_stop_the_proof(monkeypatch):
    """BrasilAgro, ITR 03/2022 v2 (24/12/2026): the control done again writes a step at the date of the rule in the rows it does not change, and v17 does not."""
    rule, old = curated("N"), controls_with([])
    monkeypatch.setattr(ingest, "accounting_controls", with_steps({}))
    one, two = ["2026-11-16"], ["2026-11-16", "2026-12-01"]
    fewer = old.filter(pl.col("canonical_id") != "r2")  # the row the file lacks is touched only by the repeated step
    for file, before in ((old, one), (fewer, None)):
        listed = [{"canonical_id": "r1", "antes": one, "refeito": two}, {"canonical_id": "r2", "antes": before, "refeito": two}]
        out, receipt = vintage.refreshed_controls(file, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
        assert receipt["162721 v1"]["estado"] == "refeito" and receipt["162721 v1"]["passo_repetido"] == listed and rule_ids(out, "r1") == {"N"}
        written = out.filter(pl.col("canonical_id") == "r1")["treatment_timeline"][0]
        assert [step["available_date"] for step in json.loads(written)] == ["2026-11-16", "2026-12-01"]  # the file keeps the history the control wrote


def test_the_receipt_lists_only_the_rows_whose_two_histories_differ(monkeypatch):
    rule, one, two = curated("N"), ["2026-11-16"], ["2026-11-16", "2026-12-01"]
    repeated = with_steps({})(document_rows(), {"rules": []}, {}, {}).select(FILE_COLUMNS)
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)  # only the file has the step
    out, receipt = vintage.refreshed_controls(repeated, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["passo_repetido"] == [{"canonical_id": name, "antes": two, "refeito": one} for name in ("r1", "r2")]
    monkeypatch.setattr(ingest, "accounting_controls", with_steps({}))  # both sides have it
    out, receipt = vintage.refreshed_controls(repeated, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["estado"] == "refeito" and "passo_repetido" not in receipt["162721 v1"]
    mixed = pl.concat([repeated.filter(pl.col("canonical_id") == "r1"), controls_with([]).filter(pl.col("canonical_id") == "r2")])  # r1 in both, r2 only done again
    out, receipt = vintage.refreshed_controls(mixed, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["passo_repetido"] == [{"canonical_id": "r2", "antes": one, "refeito": two}]


@pytest.mark.parametrize("extras", [({"analytic_value": "9"},), ({"control_restrictions": ["x"]},), ({"quality_status": "x"},), ({"analytical_scale": "MIL"},),
                                    ({"applied_rule_ids": ["R"]},), ({"control_warnings": sorted(vintage.ENGINE_WARNINGS)},), ({"analytic_value": "9"}, {})])
def test_a_step_that_changes_something_or_goes_back_to_an_older_state_stops_the_proof(monkeypatch, extras):
    monkeypatch.setattr(ingest, "accounting_controls", with_steps(*extras))
    rule, old = curated("N"), controls_with([])
    for file in (old, old.filter(pl.col("canonical_id") != "r2")):
        with pytest.raises(RuntimeError, match="não devolvem"):
            vintage.refreshed_controls(file, {KEY: document_rows()}, {"rules": [rule]}, [rule], None, {}, {})


def test_the_engine_reads_no_other_control_warning():
    """ENGINE_WARNINGS holds every warning the package looks for; a new reader has to enter there. The three files left out write or compare the warnings."""
    writers = {"accounting_controls.py", "ingest.py", "vintage.py"}
    readers = [(p.name, line.strip()) for p in Path("marketdata").rglob("*.py") if p.name not in writers for line in p.read_text("utf8").splitlines() if "control_warnings" in line]
    named = [line for _, line in readers if "'account_controls'" not in line]
    assert named and all(any(w in line for w in vintage.ENGINE_WARNINGS) for line in named)


def test_a_document_missing_from_the_vintage_stops_unless_its_rules_are_already_there(monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    rule = curated("N")
    with pytest.raises(RuntimeError, match="não traz o documento"):
        vintage.refreshed_controls(controls_with([]), {KEY: None}, {"rules": [rule]}, [rule], None, {}, {})
    old = controls_with([rule])
    out, receipt = vintage.refreshed_controls(old, {KEY: None}, {"rules": [rule]}, [rule], None, {}, {})
    assert receipt["162721 v1"]["estado"] == "em_dia_pela_marca" and out.equals(old)
    with pytest.raises(RuntimeError, match="não traz o documento"):  # with a ledger the rules changed, and only the document proves what they do
        vintage.refreshed_controls(old, {KEY: None}, {"rules": [rule]}, [rule], [], {}, {})


def test_a_changed_or_removed_rule_is_undone_from_the_ledger(monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    rule = curated("N")
    old = controls_with([rule])
    out, receipt = vintage.refreshed_controls(old, {KEY: document_rows()}, {"rules": []}, [], [rule], {}, {})
    assert receipt["162721 v1"]["estado"] == "refeito" and out.equals(controls_with([]).sort("canonical_id"))
    with pytest.raises(RuntimeError, match="não existe mais"):  # without a ledger a rule id the file shows and the rules lack cannot be undone
        vintage.refreshed_controls(old, {KEY: document_rows()}, {"rules": []}, [], None, {}, {})


def test_unapplied_finds_a_rule_missing_from_its_row_or_changed_since_the_ledger(tmp_path):
    documents, controls = tmp_path / "documentos.parquet", tmp_path / "controles.parquet"
    pl.DataFrame({"document_id": ["162721"], "filing_version": [1]}).write_parquet(documents)
    rule, elsewhere = curated("N"), curated("F", canonical_id="q", document_id="555")
    controls_with([]).write_parquet(controls)
    assert vintage.unapplied([rule, elsewhere], None, controls, [documents]) == ["N"]
    controls_with([rule]).write_parquet(controls)
    assert vintage.unapplied([rule, elsewhere], None, controls, [documents]) == []
    assert vintage.unapplied([rule], [rule | {"reason": "antes"}], controls, [documents]) == ["N"]
    assert vintage.unapplied([], None, controls, [documents]) == []


def test_the_run_stops_on_a_curated_rule_its_controls_lack(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", {})  # the control policy before the ledger: only the curated rules are checked here
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run = update.Run("b", tmp_path)
    run.configs.mkdir(parents=True)
    documents, controls = tmp_path / "documentos.parquet", tmp_path / "controles.parquet"
    pl.DataFrame({"document_id": ["162721"], "filing_version": [1]}).write_parquet(documents)
    controls_with([]).write_parquet(controls)
    (run.configs / "basic_config_v17.json").write_text(json.dumps({"account_controls": str(controls)}))
    for name in ("run_pit", "run_restated"):
        run.config(name).write_text(json.dumps({"documents": str(documents)}))
    assert update.curated_rules_guard(run) == {"regras_curadas": 0}
    (tmp_path / vintage.LIVE_RULES).parent.mkdir(parents=True)
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [curated("N")]}))
    with pytest.raises(RuntimeError, match="prepare de novo"):
        update.curated_rules_guard(run)
    controls_with([curated("N")]).write_parquet(controls)
    assert update.curated_rules_guard(run) == {"regras_curadas": 1, "regras_na_rodada": 1, "documentos_na_rodada": 1, "documentos_de_regra_fora_da_rodada": {},
                                               "com_registro": False, "politica_igual": True}
    vintage.write_ledger(tmp_path, [curated("N", reason="outra")])
    with pytest.raises(RuntimeError, match="prepare de novo"):
        update.curated_rules_guard(run)


def test_a_path_already_replaced_is_not_replaced_again():
    used = {}
    table = {r"C:\m\vivo_rodada4\insumos\a.parquet": r"C:\m\vivo_rodada4_1\insumos\a.parquet", r"C:\m\vivo_rodada4": r"C:\m\vivo_rodada4_1"}
    value = {"a": r"C:\m\vivo_rodada4\insumos\a.parquet", "b": r"C:\m\vivo_rodada4\regeneracao"}
    assert update.replace_paths(value, table, used) == {"a": r"C:\m\vivo_rodada4_1\insumos\a.parquet", "b": r"C:\m\vivo_rodada4_1\regeneracao"}
    assert used == {r"C:\m\vivo_rodada4\insumos\a.parquet": 1, r"C:\m\vivo_rodada4": 1}


def test_a_vintage_carries_the_inputs_of_the_earlier_run_it_did_not_write(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    earlier = update.Run("a", tmp_path)
    (earlier.work / "insumos").mkdir(parents=True)
    earlier.configs.mkdir()
    (earlier.work / "insumos/dicionario_obra_concessao.json").write_text("{}")
    (earlier.work / "insumos/contas.parquet").write_text("antes")
    earlier.config("run_pit").write_text(json.dumps({"dictionary": str(earlier.work / "insumos/dicionario_obra_concessao.json"),
                                                     "stages": [{"accounts": str(earlier.work / "insumos/contas.parquet")}], "workers": 2}))
    inputs = tmp_path / "vivo_b/insumos"
    inputs.mkdir(parents=True)
    (inputs / "contas.parquet").write_text("com a safra")
    assert update._carry_inputs(earlier, inputs) == ["dicionario_obra_concessao.json"]
    assert (inputs / "dicionario_obra_concessao.json").read_text() == "{}" and (inputs / "contas.parquet").read_text() == "com a safra"


def test_each_document_is_done_again_with_its_own_rules_only(monkeypatch):
    """The catalog has rules of every document; the controls of one read only its own, in the order of the catalog, now and in the earlier run."""
    mine, other = curated("N"), curated("OUTRO")
    other["match"] = other["match"] | {"document_id": "999"}
    seen = []

    def controls(frame, catalog, *args, **kwargs):
        seen.append([r["rule_id"] for r in catalog["rules"]])
        return fake_controls(frame, catalog, *args, **kwargs)

    monkeypatch.setattr(ingest, "accounting_controls", controls)
    vintage.refreshed_controls(controls_with([]), {KEY: document_rows()}, {"rules": [other, mine]}, [other, mine], [other], {}, {})
    assert seen == [[mine["rule_id"]], []]


def test_the_whole_catalog_is_validated_even_when_no_document_uses_the_rule():
    row = {k: None for k in SELECTORS_OF_A_RULE}
    evidence = dict(source_url="u", source_sha256="s", source_location="l", evidence_available_date="2026-01-01", review_date="2026-01-01")
    good = {"rule_id": "A", "match": row, "action": "restrict", "review_status": "approved", "reason": "r", "category": "c", "expected_normalized_value": "0", **evidence}
    VALIDATED_RULES({"rules": [good]})
    with pytest.raises(ValueError, match="Duplicate"):
        VALIDATED_RULES({"rules": [good, good]})
    with pytest.raises(ValueError):
        VALIDATED_RULES({"rules": [good | {"review_date": "0261-21-4c"}]})


def test_a_vintage_with_no_new_document_applies_a_new_curated_rule_and_nothing_else(tmp_path, monkeypatch):
    rule = curated("N")
    earlier = tmp_path / "anterior"
    earlier.mkdir()
    documents, controls = earlier / "documentos.parquet", earlier / "account_controls_reviewed_v12.parquet"
    pl.DataFrame({"document_id": ["162721"], "filing_version": [1], "cd_cvm": ["004448"]}).write_parquet(documents)
    controls_with([]).write_parquet(controls)
    (earlier / "basic.json").write_text("{}")
    accounts = {v: earlier / f"contas_{v}.parquet" for v in ("pit", "restated")}
    for path in accounts.values():
        pl.DataFrame({"canonical_id": ["r1"]}).write_parquet(path)
    runs = {v: {"documents": str(documents), "stages": [{"name": "basic", "engine": "basic", "config": str(earlier / "basic.json"), "accounts": str(accounts[v])}]} for v in accounts}
    monkeypatch.setattr(vintage, "archives", lambda folder: [("itr", 2026, tmp_path / "itr.zip")])
    monkeypatch.setattr(vintage.download, "archive_index", lambda *a: pl.DataFrame({"document_id": ["162721"]}))
    monkeypatch.setattr(vintage.ingest, "SELECTION", vintage.Path("selecao.parquet"))
    pl.DataFrame({"company_id": ["BR_CVM_004448"]}).write_parquet(tmp_path / "selecao.parquet")
    monkeypatch.setattr(vintage.ingest, "load_reference", lambda *a: {})
    monkeypatch.setattr(vintage.ingest, "bindings", lambda reference: [{"codigo_cvm": "004448"}])
    monkeypatch.setattr(vintage.download, "detect", lambda *a: {"novos": pl.DataFrame({"document_id": []}, schema={"document_id": pl.String}),
                                                                 "reversionados": pl.DataFrame(), "sumidos": pl.DataFrame({"document_id": []})})
    monkeypatch.setattr(vintage, "released", lambda found, wanted, reference: {"itr_2026": document_rows()} if wanted == ["162721"] else {})
    monkeypatch.setattr(vintage, "release_catalog", lambda root: {"rules": vintage.curated_rules(root)})
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    validated = []
    monkeypatch.setattr(ingest, "validated_rules", lambda catalog: validated.append([r["rule_id"] for r in catalog["rules"]]))
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    with pytest.raises(RuntimeError, match="nenhuma regra curada nem a política"):
        vintage.build(tmp_path, tmp_path, runs, controls, {}, inputs, tmp_path / "trabalho")
    (tmp_path / vintage.LIVE_RULES).parent.mkdir(parents=True)
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [rule]}))
    receipt = vintage.build(tmp_path, tmp_path, runs, controls, {}, inputs, tmp_path / "trabalho")
    assert validated == [[rule["rule_id"]]]  # the whole catalog, once
    assert receipt["novos"] == 0 and receipt["controles_refeitos"]["162721 v1"]["estado"] == "refeito"
    assert set(receipt["trocas"]) == {str(p) for p in (*accounts.values(), documents, controls)}
    assert all(pl.read_parquet(inputs / p.name).equals(pl.read_parquet(p)) for p in (*accounts.values(), documents))
    assert rule_ids(pl.read_parquet(inputs / controls.name), "r1") == {"N"}
    assert vintage.applied_ledger(inputs / controls.name) == [rule]
    assert vintage.unapplied([rule], [rule], inputs / controls.name, [documents]) == []
    again = tmp_path / "insumos2"
    again.mkdir()
    with pytest.raises(RuntimeError, match="nenhuma regra curada nem a política"):  # from the new inputs, with their ledger, nothing is left to do
        vintage.build(tmp_path, tmp_path, runs | {}, inputs / controls.name, {}, again, tmp_path / "trabalho2")


def test_a_vintage_preparation_with_no_new_document_ends_with_its_receipt(tmp_path, monkeypatch):
    """R1b, 11/12/2026: with no new document the build writes no work folder, and the preparation stopped removing it."""
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", {})  # the control policy before the ledger: only the curated rules are checked here
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    earlier = update.Run("a", tmp_path)
    (earlier.work / "insumos").mkdir(parents=True)
    earlier.configs.mkdir()
    selection = tmp_path / vintage.ingest.SELECTION
    selection.parent.mkdir(parents=True)
    pl.DataFrame({"company_id": ["A"]}).write_parquet(selection)
    (tmp_path / "politica.json").write_text(json.dumps({"comparison_allowance": {}}))
    controls = earlier.work / "insumos/controles.parquet"
    controls.write_text("antes")
    for name in ("run_pit", "run_restated"):
        earlier.config(name).write_text(json.dumps({"selection": str(selection), "comparability_policy": str(tmp_path / "politica.json"),
                                                    "snapshot_cutoff": "2026-11-24", "documents": str(earlier.work / "insumos/documentos.parquet"), "stages": []}))
    (earlier.configs / "basic_config_v17.json").write_text(json.dumps({"account_controls": str(controls)}))
    (tmp_path / "safra").mkdir()
    (tmp_path / "safra/manifest.json").write_text(json.dumps({"baixada_em": "2026-11-24"}))

    def build(root, folder, configs, controls, allowance, inputs, work):
        (inputs / "controles.parquet").write_text("refeito")
        return {"novos": 0, "trocas": {str(controls): str(inputs / "controles.parquet")}}

    monkeypatch.setattr(vintage, "build", build)
    receipt = update.prepare_vintage("b", tmp_path / "safra", "a", root=tmp_path, minimum_gb=0)
    run = update.Run("b", tmp_path)
    assert receipt["novos"] == 0 and receipt["trava_regras_curadas"] == {"regras_curadas": 0} and (run.work / "preparo.json").exists()
    assert json.loads(run.config("basic_config_v17").read_text())["account_controls"] == str(run.work / "insumos/controles.parquet")


def test_a_change_of_the_control_policy_redoes_the_documents_no_proof_covers(tmp_path, monkeypatch):
    on = {"reconciliation_before_documentary_rules": ingest.RECONCILIATION_BEFORE_RULES}
    controls = tmp_path / "controles.parquet"
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", {})
    assert vintage.ledger_policy(controls) == vintage.POLICY_BEFORE_LEDGER == ingest.control_policy()
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", on)
    vintage.write_ledger(tmp_path, [])
    assert vintage.ledger_policy(controls) == ingest.CONTROL_RULES | on
    catalog = {"rules": [curated("A", document_id="1"), curated("B", document_id="2"), curated("C", document_id="3", action="correct")]}
    known = {("1", 1), ("2", 1), ("3", 1), ("4", 1)}
    assert vintage.policy_stale(tmp_path, catalog, ingest.control_policy(), known) == []
    assert vintage.policy_stale(tmp_path, catalog, vintage.POLICY_BEFORE_LEDGER, known) == [("1", 1), ("2", 1)]  # a correction is judged as corrected
    (tmp_path / vintage.POLICY_PROOFS).parent.mkdir(parents=True)
    (tmp_path / vintage.POLICY_PROOFS).write_text(json.dumps({"provas": [{"de": vintage.POLICY_BEFORE_LEDGER, "para": ingest.control_policy(), "documentos_sem_mudanca": ["1 v1"]}]}))
    assert vintage.policy_stale(tmp_path, catalog, vintage.POLICY_BEFORE_LEDGER, known) == [("2", 1)]
    with pytest.raises(RuntimeError, match="chaves do motor"):
        vintage.policy_stale(tmp_path, catalog, {"owners_total_without_nci": {"version": "outra"}}, known)


def test_a_document_is_done_again_with_the_new_policy_after_proving_the_old_one(monkeypatch):
    on = {"reconciliation_before_documentary_rules": ingest.RECONCILIATION_BEFORE_RULES}

    def policy_controls(frame, catalog, basic_config, allowance, live=None):
        out = fake_controls(frame, catalog, basic_config, allowance)
        live = ingest.LIVE_CONTROL_RULES if live is None else live
        if not live:
            return out
        return out.with_columns(pl.when(pl.col("canonical_id") == "r2").then(pl.lit('[{"available_date": "2026-11-16", "applied_rule_ids": [], "x": 1}]'))
                                .otherwise(pl.col("treatment_timeline")).alias("treatment_timeline"))

    monkeypatch.setattr(ingest, "accounting_controls", policy_controls)
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", on)
    rule = curated("N")
    old = controls_with([rule])
    out, receipt = vintage.refreshed_controls(old, {KEY: document_rows()}, {"rules": [rule]}, [rule], [rule], {}, {}, before_live={})
    assert receipt["162721 v1"]["estado"] == "refeito" and "x" in out.filter(pl.col("canonical_id") == "r2")["treatment_timeline"][0]
    assert out.filter(pl.col("canonical_id") != "r2").equals(old.filter(pl.col("canonical_id") != "r2").sort("canonical_id"))
    with pytest.raises(RuntimeError, match="não devolvem"):  # the earlier controls were not written with the policy said to be theirs
        vintage.refreshed_controls(old, {KEY: document_rows()}, {"rules": [rule]}, [rule], [rule], {}, {}, before_live=on)
    with pytest.raises(RuntimeError, match="não traz o documento"):  # a policy change is never taken as applied by the marks
        vintage.refreshed_controls(old, {KEY: None}, {"rules": [rule]}, [rule], None, {}, {}, before_live={})


def test_the_run_stops_when_the_policy_changed_on_a_document_no_proof_covers(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run = update.Run("b", tmp_path)
    run.configs.mkdir(parents=True)
    documents, controls = tmp_path / "documentos.parquet", tmp_path / "controles.parquet"
    pl.DataFrame({"document_id": ["162721", "999"], "filing_version": [1, 1]}).write_parquet(documents)
    controls_with([]).write_parquet(controls)
    (run.configs / "basic_config_v17.json").write_text(json.dumps({"account_controls": str(controls)}))
    for name in ("run_pit", "run_restated"):
        run.config(name).write_text(json.dumps({"documents": str(documents)}))
    (tmp_path / vintage.CATALOG).parent.mkdir(parents=True)
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": [curated("V8", canonical_id="q", document_id="999")]}))
    assert ingest.control_policy() != vintage.POLICY_BEFORE_LEDGER  # the rule is on: a run from before the ledger is checked by the proof
    with pytest.raises(RuntimeError, match="política dos controles mudou"):
        update.curated_rules_guard(run)
    (tmp_path / vintage.POLICY_PROOFS).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / vintage.POLICY_PROOFS).write_text(json.dumps({"provas": [{"de": vintage.POLICY_BEFORE_LEDGER, "para": ingest.control_policy(), "documentos_sem_mudanca": ["999 v1"]}]}))
    assert update.curated_rules_guard(run) == {"regras_curadas": 0, "regras_na_rodada": 0, "documentos_na_rodada": 0, "documentos_de_regra_fora_da_rodada": {},
                                               "com_registro": False, "politica_igual": False}


def test_the_policy_proof_of_the_repository_covers_the_documents_of_v17():
    root = vintage.Path(__file__).resolve().parents[1]
    proof = json.loads((root / vintage.POLICY_PROOFS).read_text("utf8"))["provas"]
    assert [p["para"] for p in proof] == [ingest.control_policy()] and proof[0]["de"] == vintage.POLICY_BEFORE_LEDGER
    assert len(proof[0]["documentos_sem_mudanca"]) == 163 and "162721 v1" not in proof[0]["documentos_sem_mudanca"]  # the one that changes is done again


# full preparation with the curated rules (fase F, bloqueio B1, 19/12/2026): the controls of the reached documents are done again from the released rows of v17

def full_setup(tmp_path, monkeypatch, rules, released=True):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", {})  # the policy of a file from before the ledger: only the curated rules count here
    (tmp_path / vintage.CATALOG).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": []}))
    if rules:
        (tmp_path / vintage.LIVE_RULES).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": rules}))
    controls, documents = tmp_path / "v17" / "controles.parquet", tmp_path / "documentos.parquet"
    controls.parent.mkdir()
    controls_with([]).write_parquet(controls)
    pl.DataFrame({"document_id": ["162721", "999"], "filing_version": [1, 1]}).write_parquet(documents)
    tables = []
    if released:
        for n, frame in enumerate((document_rows(), document_rows().head(1))):  # the same rows in two rounds: one per canonical_id
            path = tmp_path / f"liberadas_{n}.parquet"
            frame.with_columns(pl.col("filing_version").cast(pl.Int32)).write_parquet(path)
            tables.append(path)
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    return controls, [documents], (lambda: tables), inputs


def test_released_rows_of_old_documents_come_from_the_released_tables(tmp_path, monkeypatch):
    _, _, tables, _ = full_setup(tmp_path, monkeypatch, [])
    rows = vintage.released_document_rows(tables(), [KEY, ("555", 1), KEY])
    assert set(rows) == {KEY, ("555", 1)} and rows[("555", 1)] is None
    assert rows[KEY]["canonical_id"].to_list() == ["r1", "r2"] and rows[KEY]["document_id"].dtype == pl.String
    assert vintage.released_document_rows([], [KEY]) == {KEY: None} and vintage.released_document_rows(tables(), []) == {}


def test_released_rows_in_batches_are_the_same_as_all_at_once(tmp_path, monkeypatch):
    """A preparo completo of 2.597 documents took over 4 GB with every released row in memory: the batches give the same rows, columns and types, one batch at a time."""
    names, tables = ("100", "162721", "200", "300"), []
    for n, chosen in enumerate((names[:2], names[1:3], names[3:])):
        frame = pl.concat([document_rows().with_columns(pl.lit(d).alias("document_id"), pl.format("{}_{}", pl.lit(d), "canonical_id").alias("canonical_id")) for d in chosen])
        frame = frame.with_columns(pl.col("filing_version").cast(pl.Int32), *([pl.lit("x").alias("so_na_primeira")] if n == 0 else []))
        tables.append(tmp_path / f"liberadas_{n}.parquet")
        frame.write_parquet(tables[-1])
    keys = [("555", 1), *((d, 1) for d in names), ("100", 2)]
    whole, rows = vintage.released_document_rows(tables, keys), vintage.ReleasedRows(tables, [*keys, keys[0]], limit=4)
    read, sizes = vintage.released_document_rows, []
    monkeypatch.setattr(vintage, "released_document_rows", lambda paths, asked, shapes: sizes.append(len(paths)) or read(paths, asked, shapes))
    parts = list(rows)
    assert [k for part in parts for k in part] == sorted(keys) and len(parts) > 1 and max(sizes) < len(tables)
    for key, frame in (item for part in parts for item in part.items()):
        assert (frame is None) == (whole[key] is None) and (frame is None or frame.equals(whole[key]) and frame.schema == whole[key].schema)
    rules = [curated(i, canonical_id=c) | {"match": curated(i, canonical_id=c)["match"] | {"document_id": d}} for i, d, c in
             (("tem", "200", "200_r1"), ("falta", "200", "r9"), ("de_outro", "300", "200_r1"), ("sem_documento", "555", "r1"))]
    assert [r["rule_id"] for r in rows.without_row(rules)] == ["falta", "de_outro"]
    assert list(vintage.ReleasedRows([], [])) == []


def test_the_controls_written_in_batches_are_those_done_at_once(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "accounting_controls", fake_controls)
    documents = [f"{n}" for n in range(100, 109)]

    def named(frame, d):
        return frame.with_columns(pl.format("{}_{}", "canonical_id", pl.lit(d)).alias("canonical_id"))  # r1_100, r1_101: the documents mix in the order of the file

    released = pl.concat([named(document_rows(), d).with_columns(pl.lit(d).alias("document_id"), pl.lit(1, pl.Int64).alias("filing_version")) for d in documents])
    released.write_parquet(tmp_path / "liberadas.parquet")
    controls, target = tmp_path / "controles.parquet", tmp_path / "novos.parquet"
    old = pl.concat([fake_controls(released, {"rules": []}, {}, {}).select(FILE_COLUMNS), treated(canonical_id="z", account_code="3.01").select(FILE_COLUMNS)]).sort("canonical_id")
    old.write_parquet(controls)
    rules = [curated(f"N{d}", canonical_id=f"r1_{d}") | {"match": curated("N", canonical_id=f"r1_{d}")["match"] | {"document_id": d}} for d in documents[::2]]
    refresh = lambda old, rows, failed: vintage.refreshed_controls(old, rows, {"rules": rules}, rules, None, {}, {}, failed=failed)  # noqa: E731
    monkeypatch.setattr(vintage, "ROWS_PER_PART", 4)
    keys = [(d, 1) for d in documents]
    whole, receipt = vintage.refreshed_controls(old, vintage.released_document_rows([tmp_path / "liberadas.parquet"], keys), {"rules": rules}, rules, None, {}, {})
    batches = vintage.ReleasedRows([tmp_path / "liberadas.parquet"], keys, limit=5)
    assert len(batches.batches) > 2
    assert vintage.refreshed_file(controls, batches, rules, target, refresh) == (receipt, whole.height)
    assert pl.read_parquet(target).equals(whole) and pl.read_parquet_schema(target) == whole.schema and not list(tmp_path.glob("controles_*"))
    absent = [*keys, ("900", 1), ("050", 1)]  # the problems of every batch come together
    with pytest.raises(RuntimeError, match="050 v1: .*; 900 v1: "):
        vintage.refreshed_file(controls, vintage.ReleasedRows([tmp_path / "liberadas.parquet"], absent, limit=5), rules, target, refresh)


def test_a_full_preparation_applies_the_curated_rules_to_old_documents_with_proof(tmp_path, monkeypatch):
    rule = curated("N")
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [rule])
    out = vintage.full_controls(tmp_path, controls, documents, tables, {}, {}, inputs)
    assert out["controles_refeitos"] == {"162721 v1": {"estado": "refeito", "linhas": {"antes": 2, "depois": 2}, "regras": ["N"]}}
    assert out["regras_na_rodada"] == {"regras_curadas": 1, "regras_na_rodada": 1, "documentos_na_rodada": 1, "documentos_de_regra_fora_da_rodada": {}}
    assert json.loads((inputs / vintage.APPLIED_RULES).read_text())["tolerancia_sha256"] == vintage.allowance_digest({})
    target = inputs / controls.name
    assert out["controles"] == str(target) and rule_ids(pl.read_parquet(target), "r1") == {"N"}
    assert vintage.applied_ledger(target) == [rule] and vintage.unapplied([rule], [rule], target, documents) == []
    assert pl.read_parquet(controls).equals(controls_with([]))  # the v17 file is not touched


def test_a_full_preparation_stops_when_the_released_rows_do_not_have_or_give_back_the_document(tmp_path, monkeypatch):
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [curated("N")], released=False)
    with pytest.raises(RuntimeError, match="pesquisador.*162721 v1: a v17 liberada não traz o documento"):
        vintage.full_controls(tmp_path, controls, documents, tables, {}, {}, inputs)
    other = tmp_path / "outra"
    other.mkdir()
    controls, documents, _, inputs = full_setup(other, monkeypatch, [curated("N")], released=False)
    path = other / "liberadas.parquet"
    document_rows((Decimal("5"), Decimal("8"))).write_parquet(path)
    with pytest.raises(RuntimeError, match="não devolvem"):
        vintage.full_controls(other, controls, documents, lambda: [path], {}, {}, inputs)
    with pytest.raises(RuntimeError, match="selecionam linha que as tabelas liberadas da v17 não têm.*r9"):  # M1: stops here, with the document
        controls, documents, tables, inputs = full_setup(other / "m1", monkeypatch, [curated("N", canonical_id="r9")])
        vintage.full_controls(other / "m1", controls, documents, tables, {}, {}, inputs)


def test_a_full_preparation_without_curated_rules_keeps_the_v17_controls(tmp_path, monkeypatch):
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [])
    assert vintage.full_controls(tmp_path, controls, documents, lambda: pytest.fail("nada a ler"), {}, {}, inputs) is None
    assert not (inputs / controls.name).exists()


def test_the_full_preparation_points_every_configuration_at_the_new_controls(tmp_path, monkeypatch):
    policy = tmp_path / "politica.json"
    policy.write_text(json.dumps({"comparison_allowance": {"a": 1}}))
    anchors = {("basic_config_v17.json",): {"account_controls": "versionado/v17/controles.parquet"}, ("configs", "run_pit_v17.json"): {"comparability_policy": str(policy)}}
    monkeypatch.setattr(update.Run, "anchor_json", lambda self, *parts: anchors[parts])
    seen = {}

    def fake(root, controls, documents, released, basic, allowance, inputs):
        seen.update(controls=controls, documents=documents, allowance=allowance)
        return {"controles": str(inputs / "controles.parquet")}

    monkeypatch.setattr(vintage, "full_controls", fake)
    table, cut = {str(tmp_path / update.DOCUMENTS): "cortado.parquet"}, []
    out = update._full_controls(update.Run("x", tmp_path), table, cut, tmp_path / "insumos")
    assert table["versionado/v17/controles.parquet"] == out["controles"] and cut == ["versionado/v17/controles.parquet"]
    assert seen["documents"] == ["cortado.parquet", str(tmp_path / update.DOCUMENTS_RESTATED)] and seen["allowance"] == {"a": 1}
    monkeypatch.setattr(vintage, "full_controls", lambda *a: None)
    table, cut = {}, []
    assert update._full_controls(update.Run("x", tmp_path), table, cut, tmp_path / "insumos") is None and table == {} and cut == []


def test_released_copies_of_a_row_that_differ_stop_the_full_preparation(tmp_path, monkeypatch):
    """Review of PR 115, C1: the same canonical_id in two released tables with another value is not resolved by the order of the files."""
    _, _, tables, _ = full_setup(tmp_path, monkeypatch, [])
    other = tmp_path / "liberadas_outra.parquet"
    document_rows((Decimal("5"), Decimal("9"))).write_parquet(other)
    with pytest.raises(ValueError, match="conteúdo diferente entre arquivos.*r2"):
        vintage.released_document_rows([*tables(), other], [KEY])
    assert vintage.released_document_rows([*tables(), tables()[0]], [KEY])[KEY].height == 2  # equal copies are one row


def test_the_receipt_and_the_guard_count_the_rules_the_run_reaches(tmp_path, monkeypatch):
    """Review of PR 115, C2: a rule of a document the run does not have (it comes with the next vintage) is listed apart, not counted as applied."""
    later = curated("L", canonical_id="q", document_id="162684")
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [curated("N"), later])
    out = vintage.full_controls(tmp_path, controls, documents, tables, {}, {}, inputs)
    assert out["regras_na_rodada"] == {"regras_curadas": 2, "regras_na_rodada": 1, "documentos_na_rodada": 1, "documentos_de_regra_fora_da_rodada": {"162684 v1": 1}}


def test_a_full_preparation_with_the_live_policy_on_redoes_the_document_by_the_policy(tmp_path, monkeypatch):
    """Review of PR 115, C4: on the PC the live policy is on and the v17 file is from before the ledger, so the document is proven with the old policy
    (before_live empty) and done again with the new one; a missing document stops even when the file already shows the rule."""
    on = {"reconciliation_before_documentary_rules": ingest.RECONCILIATION_BEFORE_RULES}

    def policy_controls(frame, catalog, basic_config, allowance, live=None):
        out = fake_controls(frame, catalog, basic_config, allowance)
        live = ingest.LIVE_CONTROL_RULES if live is None else live
        if not live:
            return out
        return out.with_columns(pl.when(pl.col("canonical_id") == "r2").then(pl.lit('[{"available_date": "2026-11-16", "applied_rule_ids": [], "x": 1}]'))
                                .otherwise(pl.col("treatment_timeline")).alias("treatment_timeline"))

    rule = curated("N")
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [rule])
    monkeypatch.setattr(ingest, "accounting_controls", policy_controls)
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", on)
    out = vintage.full_controls(tmp_path, controls, documents, tables, {}, {}, inputs)
    assert out["controles_refeitos"]["162721 v1"]["estado"] == "refeito" and out["politica_dos_controles"]["antes"] == vintage.POLICY_BEFORE_LEDGER
    written = pl.read_parquet(inputs / controls.name)
    assert rule_ids(written, "r1") == {"N"} and "x" in written.filter(pl.col("canonical_id") == "r2")["treatment_timeline"][0]
    marked = tmp_path / "marcado"
    controls, documents, _, inputs = full_setup(marked, monkeypatch, [rule], released=False)
    controls_with([rule]).write_parquet(controls)  # the file already shows the rule: without the policy on, this would pass by the marks
    monkeypatch.setattr(ingest, "accounting_controls", policy_controls)
    monkeypatch.setattr(ingest, "LIVE_CONTROL_RULES", on)
    with pytest.raises(RuntimeError, match="não traz o documento"):
        vintage.full_controls(marked, controls, documents, lambda: [], {}, {}, inputs)


def test_prepare_with_the_v17_contracts_does_not_redo_the_controls(tmp_path, monkeypatch):
    """Review of PR 115, C4: --contratos-v17 keeps the v17 controls file; the full preparation calls _full_controls only without it."""
    import inspect
    import re
    source = inspect.getsource(update.prepare)
    assert re.search(r"\n    if not v17_contracts:[^\n]*\n        controls = _full_controls\(", source) and source.count("_full_controls(") == 1


# the proof date of a rule of the v17 catalog (researcher's card of 24/12/2026: the scale rule holds from the first document that proves it)

ENTRY = {"document_id": "162721", "filing_version": 1, "prefixo": "V12-SCALE-162721-", "de": "2013-11-26", "para": "2011-06-15", "reason": "nova",
         "source_location": "documento 9734"}


def scale_rule(canonical_id="r1", day="2013-11-26", **over):
    return curated(f"V12-SCALE-162721-{canonical_id}", canonical_id=canonical_id, action="correct", evidence_available_date=day, reason="antiga",
                   source_location="documento 33260") | over


def dated_controls(frame, catalog, basic_config, allowance, live=None):
    """The engine's controls in small, with the date: a rule changes its row from its evidence date on, and the timeline has both states."""
    rules = {r["match"]["canonical_id"]: r for r in catalog["rules"]}
    out = []
    for row in frame.iter_rows(named=True):
        rule = rules.get(row["canonical_id"])
        steps = [{"available_date": "2011-04-27", "applied_rule_ids": []}] + ([{"available_date": rule["evidence_available_date"], "applied_rule_ids": [rule["rule_id"]]}]
                                                                             if rule else [])
        out.append(treated(canonical_id=row["canonical_id"], account_code="3.01", raw_analytic_value=row["raw_analytic_value"],
                           applied_rule_ids=[rule["rule_id"]] if rule else [], treatment_timeline=json.dumps(steps)))
    return pl.concat(out)


def dates_setup(tmp_path, monkeypatch, entries=(ENTRY,)):
    controls, documents, tables, inputs = full_setup(tmp_path, monkeypatch, [])
    monkeypatch.setattr(ingest, "accounting_controls", dated_controls)
    rules = [scale_rule()]
    (tmp_path / vintage.CATALOG).write_text(json.dumps({"rules": rules}))
    dated_controls(document_rows(), {"rules": rules}, {}, {}).select(FILE_COLUMNS).write_parquet(controls)
    path = tmp_path / vintage.EVIDENCE_DATES
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"documentos": list(entries)}))
    return controls, documents, tables, inputs


def test_a_proof_date_moves_the_rules_of_its_document_and_no_other():
    other = curated("V12-SCALE-9734-r1", document_id="9734", evidence_available_date="2013-11-26")
    out = vintage.with_evidence_dates([scale_rule(), other, scale_rule("r2")], [ENTRY])
    assert [r["evidence_available_date"] for r in out] == ["2011-06-15", "2013-11-26", "2011-06-15"]
    assert out[0]["reason"] == "nova" and out[0]["source_location"] == "documento 9734" and out[1] is other and out[0]["rule_id"] == "V12-SCALE-162721-r1"


@pytest.mark.parametrize("rules, entry", [([], ENTRY), ([scale_rule(day="2012-01-01")], ENTRY), ([scale_rule(), scale_rule("r2", day="2012-01-01")], ENTRY),
                                          ([scale_rule()], ENTRY | {"para": "2014-01-01"}), ([scale_rule()], ENTRY | {"filing_version": 2})])
def test_a_proof_date_that_does_not_find_its_rules_stops(rules, entry):
    with pytest.raises(ValueError, match="datas_de_prova"):
        vintage.with_evidence_dates(rules, [entry])


VALUES = ENTRY | {"para": "2013-11-26", "valores": {"r1": "-933000"}}


def test_an_entry_with_values_puts_them_in_the_place_of_the_scale_factor_of_its_rows_only():
    rules = [scale_rule(factor="1000", corrected_scale="MIL"), scale_rule("r2", factor="1000")]
    for rule in rules:
        rule.pop("corrected_value", None)
    out = vintage.with_evidence_dates(rules, [VALUES])
    assert out[0]["corrected_value"] == "-933000" and "factor" not in out[0] and out[0]["corrected_scale"] == "MIL" and out[0]["reason"] == "nova"
    assert out[0]["evidence_available_date"] == "2013-11-26" and out[1] is rules[1] and rules[0]["factor"] == "1000"


@pytest.mark.parametrize("factor, entry", [({"factor": "1000"}, VALUES | {"valores": {"r1": "1", "outra": "2"}}), ({"factor": "1000"}, VALUES | {"valores": {}}),
                                           ({"factor": "1000"}, VALUES | {"para": "2014-01-01"}), ({}, VALUES)])
def test_an_entry_with_values_stops_without_a_scale_rule_for_each_row(factor, entry):
    with pytest.raises(ValueError, match="datas_de_prova"):
        vintage.with_evidence_dates([scale_rule(**factor)], [entry])


def test_a_full_preparation_dates_the_rule_from_the_first_proof_after_giving_back_the_v17_controls(tmp_path, monkeypatch):
    controls, documents, tables, inputs = dates_setup(tmp_path, monkeypatch)
    before = controls.read_bytes()
    out = vintage.full_controls(tmp_path, controls, documents, tables, {}, {}, inputs)
    assert out["controles_refeitos"]["162721 v1"]["estado"] == "refeito" and out["datas_de_prova"] == {"antes": [], "depois": [ENTRY]}
    target = inputs / controls.name
    steps = json.loads(pl.read_parquet(target).filter(pl.col("canonical_id") == "r1")["treatment_timeline"][0])
    assert steps[1] == {"available_date": "2011-06-15", "applied_rule_ids": ["V12-SCALE-162721-r1"]}
    assert controls.read_bytes() == before and vintage.ledger_dates(target) == [ENTRY]
    assert vintage.redated_documents(vintage.ledger_dates(target), [ENTRY], {KEY}) == []
    again = tmp_path / "de_novo"
    again.mkdir()
    assert vintage.full_controls(tmp_path, target, documents, tables, {}, {}, again) is None  # already written with it
    (tmp_path / vintage.EVIDENCE_DATES).unlink()  # taken out, it undoes itself, with the same proof
    vintage.full_controls(tmp_path, target, documents, tables, {}, {}, again)
    assert pl.read_parquet(again / controls.name).equals(pl.read_parquet(controls))


def test_a_proof_date_stops_when_the_released_rows_do_not_give_back_the_controls(tmp_path, monkeypatch):
    controls, documents, _, inputs = dates_setup(tmp_path, monkeypatch)
    path = tmp_path / "outras.parquet"
    document_rows((Decimal("6"), Decimal("7"))).write_parquet(path)
    with pytest.raises(RuntimeError, match="não devolvem"):
        vintage.full_controls(tmp_path, controls, documents, lambda: [path], {}, {}, inputs)


def test_the_run_stops_when_a_proof_date_is_not_in_its_controls(tmp_path, monkeypatch):
    controls, documents, _, _ = dates_setup(tmp_path, monkeypatch)
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run = update.Run("b", tmp_path)
    run.configs.mkdir(parents=True)
    (run.configs / "basic_config_v17.json").write_text(json.dumps({"account_controls": str(controls)}))
    for name in ("run_pit", "run_restated"):
        run.config(name).write_text(json.dumps({"documents": str(documents[0])}))
    with pytest.raises(RuntimeError, match="data da prova mudou"):
        update.curated_rules_guard(run)
    vintage.write_ledger(controls.parent, [], None, [ENTRY])
    assert update.curated_rules_guard(run)["regras_curadas"] == 0


def test_the_proof_dates_of_the_repository_name_their_document_and_release_rule():
    root = vintage.Path(__file__).resolve().parents[1]
    entries = vintage.evidence_dates(root)
    quarters = [e for e in entries if e["reason"] == "quarter_column_repeats_year_to_date"]  # tests/test_schlosser_trimestres.py confere os valores
    assert len(quarters) == 13 and all(e["de"] == e["para"] and e["valores"] for e in quarters)
    alone = [e for e in entries if e["reason"] == "owners_profit_confirmed_by_individual_statement"]  # janelas_fora_do_catalogo_20261225/escala_valores.json
    assert len(alone) == 11 and {e["company_id"] for e in alone} == {"BR_CVM_003549", "BR_CVM_023426"} and all(e["de"] == e["para"] and e["valores"] for e in alone)
    others = [e for e in entries if e not in quarters and e not in alone]
    assert [(e["document_id"], e["filing_version"], e["de"], e["para"]) for e in others] == [
        ("6707", 1, "2013-11-26", "2011-06-15"), ("6725", 2, "2013-11-26", "2011-06-15"),
        ("114676", 1, "2023-05-09", "2022-05-10"), ("115809", 2, "2023-05-09", "2022-05-27"),
        ("104648", 1, "2021-05-20", "2021-05-20"), ("107954", 1, "2021-08-16", "2021-08-16"), ("115264", 1, "2022-05-16", "2022-05-16"),
        ("130096", 1, "2023-08-10", "2023-08-10")]
    assert [e["document_id"] for e in others if "valores" in e] == ["104648", "107954", "115264", "130096"]
    marks = {mark for name in ("data_prova_escala_20261224", "sinal_trocado_20261224", "divisao_do_lucro_20261225", "schlosser_trimestres_20261225", "divisao_do_lucro_complemento_20261225", "janelas_fora_do_catalogo_20261225")
             for rule in [json.loads((root / f"versionado/live/regras_release/{name}.json").read_text("utf8"))]
             if vintage.EVIDENCE_DATES.as_posix() in rule["documentos"] for mark in rule["marcas"]}
    assert {e["prefixo"] for e in entries if e not in alone} <= marks
    assert {e["prefixo"] + row[:20] for e in alone for row in e["valores"]} == {mark for mark in marks if mark.startswith("V12-SCALE-") and not mark.endswith("-")}  # a marca inteira: a regra explica só as doze linhas
