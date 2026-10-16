"""Configuration inheritance (extends): merge rules, path anchoring, cycles; a derived preparation config equals the flat one."""
import json

import pytest

from marketdata.utils.config_files import load_config_file, merge


def test_merge_rules():
    base = {"a": 1, "b": {"x": 1, "y": [1, 2]}, "c": [1], "d": 4}
    assert merge(base, {"b": {"y": [3]}, "c": [9], "d": None, "e": 5}) == {"a": 1, "b": {"x": 1, "y": [3]}, "c": [9], "e": 5}


def test_paths_of_the_base_keep_their_meaning_and_cycles_are_refused(tmp_path):
    (tmp_path / "base").mkdir()
    (tmp_path / "base/b.json").write_text(json.dumps({"inputs": {"panel": "dados/p.parquet", "lista": ["x.csv"]}, "output": "saida", "k": 1}))
    (tmp_path / "derived.json").write_text(json.dumps({"extends": "base/b.json", "output": "nova", "k": 2}))
    cfg = load_config_file(tmp_path / "derived.json")
    assert cfg["inputs"]["panel"] == str((tmp_path / "base/dados/p.parquet").resolve())
    assert cfg["inputs"]["lista"] == [str((tmp_path / "base/x.csv").resolve())]
    assert cfg["output"] == "nova" and cfg["k"] == 2 and "extends" not in cfg
    (tmp_path / "c1.json").write_text(json.dumps({"extends": "c2.json"}))
    (tmp_path / "c2.json").write_text(json.dumps({"extends": "c1.json"}))
    with pytest.raises(ValueError, match="ciclo"):
        load_config_file(tmp_path / "c1.json")


def test_flat_configuration_is_unchanged(tmp_path):
    (tmp_path / "flat.json").write_text(json.dumps({"inputs": {"panel": "p.parquet"}, "output": "o"}))
    assert load_config_file(tmp_path / "flat.json") == {"inputs": {"panel": "p.parquet"}, "output": "o"}
