"""A vintage becomes the inputs of a run. The proof against v17 is data/audits/atualizacao_20261031/conferir_safra.py and conferir_safra_piloto.py."""
import json
from decimal import Decimal

import polars as pl
import pytest

from marketdata.live import incremental, ingest, update, vintage
from marketdata.utils.files import compute_file_sha256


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
    (tmp_path / vintage.LIVE_RULES).write_text(json.dumps({"rules": [{"rule_id": "B"}]}), encoding="utf8")
    assert vintage.release_catalog(tmp_path) == {"version": "v8", "rules": [{"rule_id": "A"}, {"rule_id": "B"}]}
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
