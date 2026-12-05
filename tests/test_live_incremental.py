"""The incremental run: reuse by company, its signatures and the gate pit_no_rewrite. The proof that it gives the full run's cells is in the replay against v17."""
import json

import polars as pl
import pytest

from marketdata.live import incremental, update
from marketdata.utils.files import compute_file_sha256


def _company_partition(*task):
    raise AssertionError("uma companhia sem mudança não pode ser recalculada")


def _one(*task):
    raise AssertionError("uma companhia sem mudança não pode ser recalculada")


def earlier_run(tmp_path):
    regeneration = tmp_path / "antes/regeneracao"
    (regeneration / "basic/companies").mkdir(parents=True)
    (regeneration / "integration_partitions").mkdir()
    (tmp_path / "antes/reintegrado/partitions").mkdir(parents=True)
    (regeneration / "basic/companies/A.parquet").write_bytes(b"linhas de A")
    (regeneration / "basic/regeneration_checkpoints.json").write_text(json.dumps({"A": {"signature": "velha", "hash": "h", "rows": 7}}))
    (tmp_path / "antes/reintegrado/partitions/A.parquet").write_bytes(b"final de A")
    (tmp_path / "antes/reintegrado/checkpoints.json").write_text(json.dumps({"completed": {"A.parquet": {"path": "velho", "sha256": "s", "rows": 3}}}))
    return tmp_path / "antes"


def partition_task(company, tmp_path):
    return ("basic", "c", "a", "d", company, str(tmp_path / f"novo/basic/companies/{company}.parquet"), "assinatura nova", None)


def test_an_unchanged_company_takes_its_file_and_the_new_signature(tmp_path):
    reuse = incremental.Reuse(earlier_run(tmp_path), {"A"})
    company, receipt = reuse(_company_partition, partition_task("A", tmp_path))
    assert company == "A" and receipt["signature"] == "assinatura nova" and receipt["rows"] == 7
    assert (tmp_path / "novo/basic/companies/A.parquet").read_bytes() == b"linhas de A" and receipt["hash"] != "h"


def test_a_changed_company_goes_to_the_real_function(tmp_path):
    reuse = incremental.Reuse(earlier_run(tmp_path), {"A"})
    calls = []

    def real(executor, function, tasks, weights, budget):
        calls.append((tasks, weights))
        yield from [(t, "calculado") for t in tasks]

    tasks = [partition_task("A", tmp_path), partition_task("B", tmp_path)]
    out = list(incremental.reusing(real, reuse)(None, _company_partition, tasks, [1.0, 2.0], 5))
    assert [t[4] for t, _ in out] == ["A", "B"] and out[1][1] == "calculado"
    assert [t[4] for t in calls[0][0]] == ["B"] and calls[0][1] == [2.0] and reuse.linked == 1


def reintegration_source(tmp_path, content=b"entrada de A"):
    source = tmp_path / "origem/A.parquet"
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(content)
    return source


def test_reintegration_reuses_only_the_source_the_earlier_run_read(tmp_path):
    earlier = earlier_run(tmp_path)
    source = reintegration_source(tmp_path)
    (earlier / "reintegrado/manifest.json").write_text(json.dumps({"inputs": {str(tmp_path / "antigo/A.parquet"): compute_file_sha256(source)}}))
    reuse = incremental.Reuse(earlier, {"A"})
    target = tmp_path / "novo/final/A.parquet"
    receipt = reuse(_one, (str(source), str(target), {}))
    assert target.read_bytes() == b"final de A" and receipt["path"] == str(target) and receipt["rows"] == 3
    assert reuse(_one, ("origem/B.parquet", "x", {})) is None


def test_reintegration_recalculates_a_source_that_changed_even_for_an_unchanged_company(tmp_path):
    earlier = earlier_run(tmp_path)
    source = reintegration_source(tmp_path)
    (earlier / "reintegrado/manifest.json").write_text(json.dumps({"inputs": {"A.parquet": "outro"}}))
    assert incremental.Reuse(earlier, {"A"})(_one, (str(source), str(tmp_path / "novo/A.parquet"), {})) is None


def _integrate_company_from_parts(*task):
    raise AssertionError("uma companhia sem mudança não pode ser recalculada")


def integration_task(company, tmp_path, renames, schema):
    return ({}, company, renames, schema, "contrato", str(tmp_path / f"novo/partes/{company}.parquet"))


def test_integration_reuses_when_renames_and_columns_are_the_same(tmp_path, monkeypatch):
    earlier = earlier_run(tmp_path)
    (earlier / "regeneracao/integration_partitions/A.parquet").write_bytes(b"parte de A")
    pl.DataFrame({"company_id": ["A", "B"], "value": [1.0, 2.0]}).write_parquet(earlier / "regeneracao/integration_recipe_changes.parquet")
    monkeypatch.setattr(incremental, "integration_shape", lambda regeneration: ({"round7": {"x": "x"}}, {"value": "Float64"}))
    changes = incremental.Reuse(earlier, {"A"})(_integrate_company_from_parts, integration_task("A", tmp_path, {"round7": {"x": "x"}}, {"value": pl.Float64}))
    assert changes["value"].to_list() == [1.0] and (tmp_path / "novo/partes/A.parquet").read_bytes() == b"parte de A"


@pytest.mark.parametrize("renames, schema", [({"round7": {"x": "round7__x"}}, {"value": pl.Float64}), ({"round7": {"x": "x"}}, {"value": pl.Float64, "nova": pl.String})])
def test_integration_recalculates_everyone_when_a_new_variable_or_column_appears(tmp_path, monkeypatch, renames, schema):
    monkeypatch.setattr(incremental, "integration_shape", lambda regeneration: ({"round7": {"x": "x"}}, {"value": "Float64"}))
    assert incremental.Reuse(earlier_run(tmp_path), {"A"})(_integrate_company_from_parts, integration_task("A", tmp_path, renames, schema)) is None


def test_a_linked_file_does_not_follow_a_replacement_of_the_new_one(tmp_path):
    source, target = tmp_path / "a", tmp_path / "pasta/b"
    source.write_bytes(b"velho")
    incremental.link(source, target)
    replacement = tmp_path / "pasta/b.partial"
    replacement.write_bytes(b"novo")
    replacement.replace(target)
    assert source.read_bytes() == b"velho"


def frames(tmp_path, rows):
    path = tmp_path / "contas.parquet"
    pl.DataFrame(rows).write_parquet(path)
    return incremental.company_signatures({"contas": path})


def test_the_signature_ignores_row_order_and_sees_any_change(tmp_path):
    base = frames(tmp_path, {"company_id": ["A", "A", "B"], "v": [1, 2, 3]})
    shuffled = frames(tmp_path, {"company_id": ["B", "A", "A"], "v": [3, 2, 1]})
    assert incremental.changed_companies(base, shuffled) == []
    assert incremental.changed_companies(base, frames(tmp_path, {"company_id": ["A", "A", "B"], "v": [1, 2, 4]})) == ["B"]
    assert incremental.changed_companies(base, frames(tmp_path, {"company_id": ["A", "A", "B", "C"], "v": [1, 2, 3, 9]})) == ["C"]
    assert incremental.changed_companies(base, frames(tmp_path, {"company_id": ["A", "A"], "v": [1, 2]})) == ["B"]


def test_a_shared_file_changes_the_shared_signature_and_a_company_input_does_not(tmp_path):
    work = tmp_path / "rodada/configs"
    work.mkdir(parents=True)
    policy, accounts = tmp_path / "politica.json", tmp_path / "contas.parquet"
    policy.write_text("{}")
    accounts.write_bytes(b"x")
    config = work / "run.json"
    config.write_text(json.dumps({"comparability_policy": str(policy), "accounts": str(accounts), "workers": 2}))
    first = incremental.shared_signature([str(config)])
    accounts.write_bytes(b"y")
    assert incremental.shared_signature([str(config)]) == first
    policy.write_text('{"novo": 1}')
    assert incremental.shared_signature([str(config)])["arquivos"] != first["arquivos"]


def test_a_rule_written_inside_a_configuration_changes_the_shared_signature(tmp_path):
    work = tmp_path / "rodada/configs"
    work.mkdir(parents=True)
    config = work / "base.json"
    config.write_text(json.dumps({"precision_evidence": {"a": {"basis": "nota 2"}}}))
    first = incremental.shared_signature([str(config)])
    config.write_text(json.dumps({"precision_evidence": {"a": {"basis": "nota 3"}}}))
    assert incremental.shared_signature([str(config)])["configuracoes"] != first["configuracoes"]


def test_the_folder_of_the_run_does_not_change_the_shared_signature(tmp_path):
    made = []
    for label in ("um", "dois"):
        work = tmp_path / label / "configs"
        work.mkdir(parents=True)
        config = work / "run.json"
        config.write_text(json.dumps({"output": str(tmp_path / label / "saida"), "stages": [{"config": str(config)}], "accounts": str(tmp_path / label / "contas.parquet")}))
        made.append(incremental.shared_signature([str(config)]))
    assert made[0] == made[1]


def cells(values, available="2026-07-01"):
    return pl.DataFrame({"company_id": ["A"] * len(values), "reference_date": ["2026-03-31"] * len(values), "variable": [f"v{i}" for i in range(len(values))], "value": values,
                         "result_available_from": [available] * len(values)}, schema_overrides={"value": pl.String})


def test_a_known_cell_cannot_change_with_a_date_inside_the_old_run():
    assert update.rewrite_violations(cells(["1"]), cells(["2"]), "2026-07-31").height == 1


def test_a_cell_can_change_when_the_new_value_came_later_or_it_was_empty():
    assert update.rewrite_violations(cells(["1"]), cells(["2"], "2026-08-15"), "2026-07-31").is_empty()
    assert update.rewrite_violations(cells([None]), cells(["2"]), "2026-07-31").is_empty()
    assert update.rewrite_violations(cells(["1"]), cells(["1"]), "2026-07-31").is_empty()


def test_a_shared_change_refuses_the_incremental(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run, earlier = update.Run("b", tmp_path), update.Run("a", tmp_path)
    earlier.work.mkdir()
    (earlier.work / incremental.SHARED_SIGNATURE).write_text(json.dumps({"arquivos": {"p": "1"}, "codigo": {}, "configuracoes": "c"}))
    monkeypatch.setattr(update, "signatures", lambda r: {"assinaturas": None, "compartilhada": {"arquivos": {"p": "2"}, "codigo": {}, "configuracoes": "c"}})
    with pytest.raises(RuntimeError, match="sem --a-partir"):
        update.plan_reuse(run, earlier)


def _contract_run(tmp_path, label, version):
    run = update.Run(label, tmp_path)
    (run.work / "insumos").mkdir(parents=True)
    run.configs.mkdir()
    contract = run.work / "insumos" / update.CONTRACTS[0]
    contract.write_text(json.dumps({"accepted_quarters": {"mode": "accepted_series_complete", "version": version, "flows": []}}), encoding="utf8")
    run.config("current_config_v17").write_text(json.dumps({"integration": {"dependency_contract": str(contract)}}), encoding="utf8")
    run.config("run_pit").write_text(json.dumps({"documents": "d.parquet"}), encoding="utf8")
    return run


def test_the_incremental_refuses_contracts_that_change_the_ttm_policy_hash(tmp_path, monkeypatch):
    # rodada 2b (01/12/2026): any change in accepted_quarters, not only the guard, gives another ttm_policy_sha256 on every row
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    earlier = _contract_run(tmp_path, "a", "v1")
    assert update._ttm_digests(earlier) == update._ttm_digests(_contract_run(tmp_path, "b", "v1"))
    assert list(update._ttm_digests(earlier)) == ["current_config_v17.json"]
    with pytest.raises(RuntimeError, match="ttm_policy_sha256.*sem --a-partir"):
        update.plan_reuse(_contract_run(tmp_path, "c", "v2"), earlier)


def test_a_view_with_two_ttm_policy_hashes_is_refused_after_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    run = update.Run("b", tmp_path)
    for variant, hashes in (("pit", ["h1", "h1"]), ("restated", ["h2", "h2"])):
        (run.work / variant / "reintegrado").mkdir(parents=True)
        pl.DataFrame({"company_id": ["A"] * len(hashes), "ttm_policy_sha256": hashes}).write_parquet(run.work / variant / "reintegrado/analytical_long.parquet")
    assert update.single_ttm_policy(run) == {"pit": ["h1"], "restated": ["h2"]}
    pl.DataFrame({"company_id": ["A", "B"], "ttm_policy_sha256": ["h2", "h3"]}).write_parquet(run.work / "restated/reintegrado/analytical_long.parquet")
    with pytest.raises(RuntimeError, match="mais de um ttm_policy_sha256"):
        update.single_ttm_policy(run)
    # a null next to a hash is two contracts, as in the analytical export
    pl.DataFrame({"company_id": ["A", "B"], "ttm_policy_sha256": ["h2", None]}).write_parquet(run.work / "restated/reintegrado/analytical_long.parquet")
    with pytest.raises(RuntimeError, match="mais de um ttm_policy_sha256"):
        update.single_ttm_policy(run)


def test_the_pilot_refuses_an_earlier_run(tmp_path):
    with pytest.raises(ValueError, match="piloto"):
        update.execute("b", pilot=True, root=tmp_path, after="a")
