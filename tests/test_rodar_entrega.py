"""v15.5 single entry point of the delivery chains (scripts/rodar_entrega.py)."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/rodar_entrega.py"
spec = importlib.util.spec_from_file_location("rodar_entrega", SCRIPT)
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def chain(tmp_path, steps):
    p = tmp_path / "cadeia.json"
    p.write_text(json.dumps({"descricao": "teste", "passos": steps}), encoding="utf8")
    return p


def test_runs_the_steps_in_order_with_the_environment_and_stops_at_the_first_error(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    code = "import os, pathlib; pathlib.Path('saida.txt').open('a').write(os.environ['MKL_THREADING_LAYER'] + os.environ['PYTHONUTF8'] + ';')"
    ok = {"nome": "a", "log": "a.log", "comando": ["{python}", "-c", code]}
    bad = {"nome": "b", "log": "b.log", "comando": ["{python}", "-c", "raise SystemExit(3)"]}
    later = {"nome": "c", "log": "c.log", "comando": ["{python}", "-c", code]}
    with pytest.raises(SystemExit, match="falhou: b"):
        R.main([str(chain(tmp_path, [ok, bad, later]))])
    assert (tmp_path / "saida.txt").read_text() == "sequential1;"  # c never ran
    R.main([str(chain(tmp_path, [ok, bad, later])), "--desde", "c"])
    assert (tmp_path / "saida.txt").read_text() == "sequential1;sequential1;"


def test_refuses_an_existing_output_and_unknown_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    (tmp_path / "entrega").mkdir()
    step = {"nome": "base", "log": "base.log", "comando": ["{python}", "-c", "pass"], "requer_ausente": "entrega"}
    with pytest.raises(SystemExit, match="já existe"):
        R.main([str(chain(tmp_path, [step]))])
    with pytest.raises(SystemExit, match="passo desconhecido"):
        R.main([str(chain(tmp_path, [step])), "--desde", "x"])


def test_the_v15_5_chain_lists_existing_scripts():
    root = SCRIPT.parents[1]
    c = R.load(root / "data/audits/didatico_v15_5_20261028/cadeia_v15_5.json")
    scripts = [a for p in c["passos"] for a in p["comando"] if a.endswith(".py")]
    assert scripts and all((root / s).exists() for s in scripts if "manifesto_estimacao" not in s and "selar_entrega" not in s)
