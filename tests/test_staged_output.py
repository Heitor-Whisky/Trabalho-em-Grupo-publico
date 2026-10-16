"""One rerun rule: products are written in <out>.partial and published at the end; leftovers of interrupted runs restart."""
import pytest

from marketdata.utils.files import begin_output, publish_output


def test_publish_and_restart_after_interruption(tmp_path):
    out = tmp_path / "produto"
    partial = begin_output(out)
    (partial / "a.txt").write_text("1")
    # interrupted run: the partial folder stays; the next run removes it and starts again
    partial = begin_output(out)
    assert not (partial / "a.txt").exists()
    (partial / "b.txt").write_text("2")
    publish_output(partial, out)
    assert (out / "b.txt").read_text() == "2" and not partial.exists()
    assert not (tmp_path / "produto.partial.marketdata").exists()


def test_refuses_foreign_or_unfinished_folders(tmp_path):
    (tmp_path / "pronto").mkdir()
    with pytest.raises(ValueError, match="sem manifest"):
        begin_output(tmp_path / "pronto")
    (tmp_path / "alheio.partial").mkdir()
    with pytest.raises(ValueError, match="não foi criada"):
        begin_output(tmp_path / "alheio")
