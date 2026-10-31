"""Code identity: import closure, independent of the working directory and of line endings; run settings out of the signature."""
import os

from marketdata.utils import code_identity as ci


def test_closure_follows_marketdata_imports_only():
    files = {p.relative_to(ci.PACKAGE_ROOT.parent).as_posix() for p in ci.import_closure("marketdata.services.formation_panel")}
    assert "marketdata/services/formation_panel.py" in files and "marketdata/services/b3_total_return.py" in files
    assert "marketdata/services/liquidity.py" in files and "marketdata/utils/files.py" in files
    assert "marketdata/services/derived_regeneration.py" not in files  # unrelated services do not count


def test_identity_does_not_depend_on_the_working_directory(tmp_path, monkeypatch):
    here = ci.code_signature("marketdata.services.estimation_preparation")
    monkeypatch.chdir(tmp_path)
    assert ci.code_signature("marketdata.services.estimation_preparation") == here


def test_hash_ignores_line_endings(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x = 1\ny = 2\n")
    b.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert ci._sha256(a) == ci._sha256(b)


def test_run_settings_are_left_out():
    cfg = {"workers": 4, "stages": [1], "integration": {"workers": 2, "memory_budget_gb": 8, "contract": "c.json"}}
    assert ci.without_run_settings(cfg) == {"stages": [1], "integration": {"contract": "c.json"}}


def test_research_commands_rerun_with_the_documented_environment():
    from marketdata import cli
    calls = []

    class Done:
        returncode = 7

    def run(argv, env):
        calls.append((argv[3:], env["PYTHONHASHSEED"], env["MKL_THREADING_LAYER"]))
        return Done()

    assert cli.ensure_research_environment("regenerate-derived", ["regenerate-derived", "c.json"], {"PYTHONHASHSEED": "123"}, run) == 7
    assert calls == [(["regenerate-derived", "c.json"], "0", "sequential")]
    ready = {"PYTHONHASHSEED": "0", "MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE"}
    for command in ("formation", "prepare-estimation", "estimate"):
        assert command in cli.DETERMINISTIC_COMMANDS
    assert cli.ensure_research_environment("regenerate-derived", ["x"], ready, run) is None
    assert cli.ensure_research_environment("status", ["status"], {}, run) is None  # other commands are untouched
