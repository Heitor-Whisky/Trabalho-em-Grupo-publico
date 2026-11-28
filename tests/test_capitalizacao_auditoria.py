"""Capitalização depois da auditoria de 28/11/2026: as decisões de quantidade de ações mudam só as linhas decididas, e a v17 não é tocada."""
import importlib.util
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/research/ff3_capitalizacao_auditoria_20261128"
ORIGIN = ROOT / "data/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
DECISIONS = ROOT / "data/audits/auditoria_20261128/curadoria_capitalizacao/decisoes_quantidade.csv"
needs_inputs = pytest.mark.skipif(not (ORIGIN.exists() and DECISIONS.exists() and (FOLDER / "capitalizacao_documental_contemporanea.parquet").exists()),
                                  reason="capitalização do Bloco 8 ou da auditoria ausente nesta instalação")


def _load(path, name, monkeypatch):
    monkeypatch.chdir(ROOT)  # os scripts leem a raiz do diretório corrente
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@needs_inputs
def test_build_changes_only_the_decided_rows(monkeypatch):
    module = _load(FOLDER / "corrigir.py", "corrigir_auditoria", monkeypatch)
    out, changed = module.build()
    origin = pl.read_parquet(ORIGIN)
    assert out.height == origin.height and changed.height == 11
    assert out.select(origin.columns).drop("me_documental").equals(origin.drop("me_documental"))
    by_key = {(r["company_id"], r["ano_mes"]): r for r in changed.iter_rows(named=True)}
    assert by_key[("BR_CVM_020788", "2025-09")]["me_documental"] is None  # sem documento até a data: NA, com causa
    meal = by_key[("BR_CVM_023574", "2022-06")]
    assert meal["me_documental"] == pytest.approx(285443030 * 1.61) and meal["me_documental_antes_auditoria"] == pytest.approx(194993030 * 1.61)
    assert pl.read_parquet(FOLDER / "capitalizacao_documental_contemporanea.parquet").equals(out)


@needs_inputs
def test_every_correction_has_a_document_delivered_by_the_formation():
    decisions = pl.read_csv(DECISIONS, infer_schema_length=0)
    acted = decisions.filter(pl.col("decisao").is_in(["corrigir", "anular"]))
    assert acted.height == 11 and (acted["entrega"] <= acted["formacao"]).all() and acted["zip_sha256"].str.len_chars().eq(64).all()
    kept = decisions.filter(pl.col("decisao") == "manter")
    assert kept.height == 6 and kept["regra"].str.starts_with("pendente_documento:").all() and kept["me_proposto"].null_count() == kept.height


def test_scale_picks_the_power_of_1000_and_the_classes_follow_the_limit(monkeypatch):
    module = _load(ROOT / "data/audits/auditoria_20261128/curadoria_capitalizacao/triagem_quantidade.py", "triagem_quantidade", monkeypatch)
    assert module.scale(77734, 35481300) == 1e3 and module.scale(285443030, 194993030) == 1.0 and module.scale(8196784980878, 3202275000) == 1e-3
    assert module.LIMIT == pytest.approx(0.139762, abs=1e-6)
