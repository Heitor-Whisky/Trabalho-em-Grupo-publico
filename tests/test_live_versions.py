"""Versions left out of the inputs (marketdata/live/versions.py): the rule that proves a first version wrong, the list a person writes, and the preparation without them."""
import json

import polars as pl
import pytest

from marketdata.live import update, versions


def _revenue(document_id, order, start, end, consolidated, individual):
    base = {"company_id": "A", "document_id": document_id, "document_key": f"A|ITR|2026-06-30|{document_id[-1]}|{document_id}", "document_type": "ITR",
            "reference_date": "2026-06-30", "statement_type": "DRE", "currency": "REAL", "scale": "MIL", "account_code": "3.01", "start_date": start, "end_date": end,
            "exercise_order": order, "equity_column": None, "quality_status": "available"}
    return [base | {"consolidated": True, "analytic_value": consolidated}, base | {"consolidated": False, "analytic_value": individual}]


def _accounts(second_consolidated=2177.0):
    rows = (_revenue("101", "ÚLTIMO", "2026-04-01", "2026-06-30", 702.8, 702.8) + _revenue("101", "PENÚLTIMO", "2025-04-01", "2025-06-30", 1900.0, 600.0)
            + _revenue("102", "ÚLTIMO", "2026-04-01", "2026-06-30", second_consolidated, 702.8) + _revenue("102", "PENÚLTIMO", "2025-04-01", "2025-06-30", 1900.0, 600.0))
    return pl.DataFrame(rows, schema_overrides={"equity_column": pl.String})


def _documents(*ids):
    return pl.DataFrame({"document_id": list(ids), "document_key": [f"A|ITR|2026-06-30|{i[-1]}|{i}" for i in ids], "company_id": ["A"] * len(ids), "document_type": ["ITR"] * len(ids),
                         "reference_date": ["2026-06-30"] * len(ids), "filing_version": [int(i[-1]) for i in ids], "filing_date": ["2026-08-05", "2026-08-06"][:len(ids)]})


def test_a_first_version_repeating_the_individual_column_is_proven_by_the_restatement_that_fixes_it():
    found = versions.proven(_accounts(), _documents("101", "102"))
    assert found.select("document_id", "substituta", "consolidado_v1", "consolidado_substituta").rows() == [("101", "A|ITR|2026-06-30|2|102", 702.8, 2177.0)]


def test_a_first_version_repeating_the_individual_column_in_both_years_is_proven_too():
    # Smart Fit DFP 2022 (124210): current and comparative both repeat the individual revenue; the curation detector misses it, the restatement proves it
    rows = (_revenue("101", "ÚLTIMO", "2026-04-01", "2026-06-30", 702.8, 702.8) + _revenue("101", "PENÚLTIMO", "2025-04-01", "2025-06-30", 600.0, 600.0)
            + _revenue("102", "ÚLTIMO", "2026-04-01", "2026-06-30", 2177.0, 702.8) + _revenue("102", "PENÚLTIMO", "2025-04-01", "2025-06-30", 1900.0, 600.0))
    found = versions.proven(pl.DataFrame(rows, schema_overrides={"equity_column": pl.String}), _documents("101", "102"))
    assert found["document_id"].to_list() == ["101"]


@pytest.mark.parametrize("accounts, documents", [(_accounts(), _documents("101")),  # no restatement: nothing replaces it
                                                 (_accounts(second_consolidated=702.8), _documents("101", "102"))])  # the restatement repeats the error
def test_without_a_restatement_that_fixes_it_the_first_version_stays(accounts, documents):
    assert versions.proven(accounts, documents).height == 0


def _write(tmp_path, **changes):
    (tmp_path / "prova.md").write_text("prova", encoding="utf8")
    entry = {"document_id": "160180", "document_key": "BR_CVM_024260|ITR|2026-06-30|1|160180", "substituta": "BR_CVM_024260|ITR|2026-06-30|2|160235",
             "motivo": "consolidado repete o individual", "prova": "prova.md"} | changes
    path = tmp_path / versions.FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"versao": "v", "data": "2026-11-30", "decisao": "pesquisador, decisão 3", "versoes": [entry]}), encoding="utf8")


def test_the_list_needs_the_proof_of_each_version(tmp_path):
    assert versions.ids(tmp_path) == []
    _write(tmp_path)
    assert versions.ids(tmp_path) == ["160180"]
    for changes, message in [({"prova": "falta.md"}, "prova ausente"), ({"motivo": ""}, "faltam"), ({"document_id": "999"}, "incoerente")]:
        _write(tmp_path, **changes)
        with pytest.raises(versions.VersionsError, match=message):
            versions.ids(tmp_path)


def test_a_proof_written_under_data_is_found_in_versionado(tmp_path):
    # 13/12/2026: the tracked proofs moved to versionado/ while the list still names data/ (the PR 89 proof on the PC stopped here)
    proof = tmp_path / "versionado" / "audits" / "x" / "prova.md"
    proof.parent.mkdir(parents=True)
    proof.write_text("prova", encoding="utf8")
    _write(tmp_path, prova="data/audits/x/prova.md")
    assert versions.ids(tmp_path) == ["160180"]


def test_a_vintage_preparation_takes_the_listed_versions_out_of_every_input_with_a_document_id(tmp_path):
    _write(tmp_path)
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    pl.DataFrame({"document_id": ["160180", "160235"], "v": [1, 2]}).write_parquet(inputs / "contas.parquet")
    pl.DataFrame({"canonical_id": ["a"]}).write_parquet(inputs / "outro.parquet")
    receipt = update._versions_out(tmp_path, inputs)
    assert receipt == {"versoes": ["160180"], "linhas": {"contas.parquet": {"antes": 2, "depois": 1}}}
    assert pl.read_parquet(inputs / "contas.parquet")["document_id"].to_list() == ["160235"]


def test_versoes_fora_without_a_listed_version_is_refused_before_any_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    with pytest.raises(ValueError, match="sem versão listada"):
        update.prepare("x", root=tmp_path, versions_out=True)
    assert not (tmp_path / "motor").exists()
