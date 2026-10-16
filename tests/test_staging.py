"""Staging: verified copy (sha256 on both sides) and safe removal only after an identical copy, inside the staging root."""
import pytest

from marketdata.utils import staging


def make_run(root):
    for rel in ["pit/lacunas/c.parquet", "pit/regeneracao/integration_partitions/A.parquet", "pit/regeneracao/execution_identity.json",
                "pit/regeneracao/basic/companies/A.parquet", "icpc09/regeneracao/x.json", "memoria.log"]:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(rel)


def test_copy_selection_check_and_removal(tmp_path, monkeypatch):
    run = tmp_path / "staging" / "rodada"
    make_run(run)
    record = staging.copy_verified(run, tmp_path / "projeto" / "rodada", staging.regeneration_selection)
    assert record["identica"] and record["arquivos"] == 5 and record["copiados"] == 5
    assert not (tmp_path / "projeto/rodada/pit/regeneracao/basic").exists()  # per-stage outputs stay out of the cut
    again = staging.copy_verified(run, tmp_path / "projeto" / "rodada", staging.regeneration_selection)
    assert again["copiados"] == 0 and again["identica"]
    with pytest.raises(ValueError, match="dentro do staging"):
        staging.remove_staging(run, record, root=tmp_path / "outro")
    removed = staging.remove_staging(run, record, root=tmp_path / "staging")
    assert len(removed) == 6 and not run.exists()


def test_removal_requires_an_identical_copy(tmp_path):
    run = tmp_path / "staging" / "r"
    make_run(run)
    (tmp_path / "copia/memoria.log").parent.mkdir(parents=True)
    (tmp_path / "copia/memoria.log").write_text("outro conteúdo")
    record = dict(staging.copy_verified(run, tmp_path / "copia"), identica=False)
    with pytest.raises(ValueError, match="idêntica"):
        staging.remove_staging(run, record, root=tmp_path / "staging")
    assert run.exists()
