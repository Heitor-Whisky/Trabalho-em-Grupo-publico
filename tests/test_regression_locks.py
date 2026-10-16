"""Regression locks as slow tests: with the current code, frozen configurations reproduce the official outputs (Parquet, exact).

Skipped by default (they rebuild bases and formations from the local research data, minutes each). Run with
    MARKETDATA_RUN_SLOW=1 python -m pytest tests/test_regression_locks.py
LOCKS lists (label, configuration, official output); the full historical set (formations v5-v11.1, bases v4-v11.3) runs with
data/audits/melhorias_20261016/rodar_travas_melhorias.py.
"""
import json
import os
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCKS = [("base_v11_4", "examples/prepare_didactic_panel_v11_4.json", "data/exports/mestrado_didatico_v11_4_20261016"),
         ("base_v11_3_1", "examples/prepare_didactic_panel_v11_3_1.json", "data/exports/mestrado_didatico_v11_3_1_20261016"),
         ("base_v11_3", "examples/prepare_didactic_panel_v11_3.json", "data/exports/mestrado_didatico_v11_3_20261006")]
FORMATIONS = [("formacao_v11_2", "data/audits/formacao_v11_2_20261005/formacao_v11_2.json", "data/audits/formacao_v11_2_20261005/resultado")]
slow = pytest.mark.skipif(os.environ.get("MARKETDATA_RUN_SLOW") != "1", reason="trava lenta: defina MARKETDATA_RUN_SLOW=1")


def relocated(config, output, kind):
    """The configuration with paths made absolute (it is rewritten elsewhere) and a new output."""
    from marketdata.utils.config_files import load_config_file
    cfg = load_config_file(ROOT / config)
    folder = (ROOT / config).parent
    cfg["inputs"] = {k: ([str((folder / x).resolve()) for x in v] if isinstance(v, list) else str((folder / v).resolve())) for k, v in cfg["inputs"].items()}
    cfg["output"] = str(output)
    return cfg


def compare(official, produced):
    tables = sorted(p.name for p in (ROOT / official).glob("*.parquet"))
    assert tables
    different = [n for n in tables if not pl.read_parquet(ROOT / official / n).equals(pl.read_parquet(produced / n))]
    assert not different, different


@slow
@pytest.mark.parametrize("label,config,official", LOCKS, ids=[x[0] for x in LOCKS])
def test_base_reproduces_the_official_output(label, config, official, tmp_path):
    if not (ROOT / official).is_dir():
        pytest.skip("saída oficial ausente nesta máquina")
    from marketdata.services import estimation_preparation
    path = tmp_path / f"{label}.json"
    path.write_text(json.dumps(relocated(config, tmp_path / "saida", "base"), ensure_ascii=False), encoding="utf8")
    estimation_preparation.execute(path)
    compare(official, tmp_path / "saida")


@slow
@pytest.mark.parametrize("label,config,official", FORMATIONS, ids=[x[0] for x in FORMATIONS])
def test_formation_reproduces_the_official_output(label, config, official, tmp_path):
    if not (ROOT / official).is_dir():
        pytest.skip("saída oficial ausente nesta máquina")
    from marketdata.services import formation_panel
    path = tmp_path / f"{label}.json"
    path.write_text(json.dumps(relocated(config, tmp_path / "saida", "formation"), ensure_ascii=False), encoding="utf8")
    formation_panel.execute(path)
    official_dir = ROOT / official
    for name in ("painel_formacao.parquet", "calendario.parquet", "candidatos_liquidez.parquet"):
        if (official_dir / name).exists():
            assert pl.read_parquet(official_dir / name).equals(pl.read_parquet(tmp_path / "saida" / name)), name
