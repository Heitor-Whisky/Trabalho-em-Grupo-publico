"""Capitalização depois da auditoria de 28/11/2026: as decisões de quantidade de ações mudam só as linhas decididas, e a v17 não é tocada."""
import importlib.util
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "versionado/research/ff3_capitalizacao_auditoria_20261128"
ORIGIN = ROOT / "versionado/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
DECISIONS = ROOT / "versionado/audits/auditoria_20261128/curadoria_capitalizacao/decisoes_quantidade.csv"
DOCUMENTS = ROOT / "versionado/audits/auditoria_20261128/documentos/decisoes_documentos.csv"
needs_inputs = pytest.mark.skipif(not (ORIGIN.exists() and DECISIONS.exists() and DOCUMENTS.exists() and (FOLDER / "capitalizacao_documental_contemporanea.parquet").exists()),
                                  reason="capitalização do Bloco 8 ou da auditoria ausente nesta instalação")


def _load(path, name, monkeypatch):
    monkeypatch.chdir(ROOT)  # os scripts leem a raiz do diretório corrente
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@needs_inputs
def test_build_changes_only_the_decided_rows(legado):
    spec = importlib.util.spec_from_file_location("corrigir_auditoria", FOLDER / "corrigir.py")  # roda na raiz legada (data/ -> versionado/)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out, changed = module.build()
    origin = pl.read_parquet(ORIGIN)
    assert out.height == origin.height and changed.height == 22
    assert out.select(origin.columns).drop("me_documental").equals(origin.drop("me_documental"))
    by_key = {(r["company_id"], r["ano_mes"]): r for r in changed.iter_rows(named=True)}
    # a MBRF3 anulada em decisoes_quantidade.csv volta com a ata de 22/09/2025: 1.437.644.362 ON menos 6 em tesouraria, ao preço da ON
    assert by_key[("BR_CVM_020788", "2025-09")]["me_documental"] == pytest.approx(1437644356 * 19.42)
    leve = by_key[("BR_CVM_008575", "2012-06")]  # desdobramento contado duas vezes: o valor cai a um terço
    assert leve["me_documental"] == pytest.approx(leve["me_documental_antes_auditoria"] / 3)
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
    documents = pl.read_csv(DOCUMENTS, infer_schema_length=0)
    assert documents.height == 12 and (documents["decisao"] == "corrigir").all() and (documents["entrega"] <= documents["formacao"]).all()
    assert documents["zip_sha256"].str.len_chars().eq(64).all()
    # cada entrada pendente da triagem tem agora uma decisão por documento
    pending = {(r["company_id"], f) for r in kept.iter_rows(named=True) for f in r["formacao"].split(";")}
    assert pending <= set(zip(documents["company_id"], documents["formacao"]))


def test_scale_picks_the_power_of_1000_and_the_classes_follow_the_limit(monkeypatch):
    module = _load(ROOT / "versionado/audits/auditoria_20261128/curadoria_capitalizacao/triagem_quantidade.py", "triagem_quantidade", monkeypatch)
    assert module.scale(77734, 35481300) == 1e3 and module.scale(285443030, 194993030) == 1.0 and module.scale(8196784980878, 3202275000) == 1e-3
    assert module.LIMIT == pytest.approx(0.139762, abs=1e-6)
