"""Catálogo do EBITDA divulgado a partir da coleta da 6a (marketdata/live/ebitda_divulgado.py) e o comando atualizar ebitda-divulgado."""
import argparse
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.fundamentals.command import update_arguments
from marketdata.live import ebitda_divulgado, update

ROOT = Path(__file__).resolve().parents[1]
CALIBRACAO = ROOT / "versionado/audits/ebitda_divulgado_calibracao_20261129"


def test_real_collection_gives_the_62_unadjusted_values():
    catalog, fora = ebitda_divulgado.montar(CALIBRACAO / "coleta_final/coleta.csv", CALIBRACAO / "documentos_candidatos.csv", None,
                                            "2026-12-06", verificar=False)
    records = catalog["records"]
    assert len(records) == 62  # os 62 valores sem ajuste do RELATORIO_6A.md
    assert {p: sum(r["proof"] == p for r in records) for p in ("declarado", "conciliacao", "rotulo_sem_qualificador")} == \
        {"declarado": 6, "conciliacao": 2, "rotulo_sem_qualificador": 54}
    assert sum(r["consolidated"] for r in records) == 60
    causas = [f["causa"].split(":")[0] for f in fora]
    assert causas.count("falta_na_coleta") == 43 and causas.count("sem_ebitda_sem_ajuste") == 28
    assert causas.count("no_catalogo_so_onde_nao_ha_consolidado") == 2
    assert len({r["id"] for r in records}) == 62
    assert all(r["filing_date"] == r["available_date"] <= "2026-12-06" for r in records)
    assert all(r["period_start"][:4] == r["period_end"][:4] and r["period_end"].endswith("-12-31") for r in records)
    # nunca o ajustado: o valor é o cvm_valor_reais da coleta
    coleta = {(r["company_id"], r["exercicio"]): r for r in csv.DictReader((CALIBRACAO / "coleta_final/coleta.csv").open(encoding="utf-8-sig"))}
    for r in records:
        assert r["value_original"] == coleta[(r["company_id"], r["period_end"][:4])]["cvm_valor_reais"]


def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def _line(company, pdf_bytes, **kw):
    base = {c: "" for c in next(csv.reader((CALIBRACAO / "coleta_final/coleta.csv").open(encoding="utf-8-sig")))}
    return base | {"company_id": company, "exercicio": "2022", "estrato": "x", "papel": "titular", "situacao": "lido",
                   "lido_por": "a", "lido_em": "2026-12-01", "conferido_por": "b", "conferencia": "imagem_da_pagina",
                   "ajustado_presenca": "nao", "conciliacao_fecha": "nao_apresentada", "tipo_documento": "Press-release",
                   "protocolo": f"{company}IPE1", "sha256": hashlib.sha256(pdf_bytes).hexdigest(), "pagina": "3", "escopo": "consolidado",
                   "periodo": "exercicio", "coluna_literal": "2022", "unidade_literal": "R$ mil", "unidade": "mil", "cvm_rotulo_literal": "EBITDA",
                   "cvm_valor_impresso": "105", "cvm_valor_reais": "105000", "cvm_fundamento": "rotulo_sem_qualificador"} | kw


SEM_CVM = {"cvm_rotulo_literal": "", "cvm_valor_impresso": "", "cvm_valor_reais": "", "cvm_fundamento": "", "pagina": ""}


def _inputs(tmp_path):
    pdfs = tmp_path / "pdfs" / "sub"
    pdfs.mkdir(parents=True)
    (pdfs / "a.pdf").write_bytes(b"A")
    (pdfs / "b.pdf").write_bytes(b"B")
    coleta = _write(tmp_path / "coleta.csv", [
        _line("C1", b"A"), _line("C2", b"B", cvm_fundamento="declarado", cvm_rotulo_literal="EBITDA (Instrução CVM 527)"), _line("C3", b"sem arquivo"),
        _line("C4", b"A"), _line("C5", b"A", situacao="falta", motivo_falta="sem_ebitda", **SEM_CVM),
        _line("C6", b"A", **SEM_CVM, ajustado_presenca="sim", ajustado_pagina="3", ajustado_rotulo_literal="EBITDA Ajustado",
              ajustado_valor_impresso="120", ajustado_valor_reais="120000"), _line("C7", b"A")])
    docs = _write(tmp_path / "documentos.csv", [
        {"company_id": c, "protocolo": f"{c}IPE1", "entrega": "2023-03-01", "link": f"https://rad/x?numProtocolo={i}"}
        for i, c in enumerate(["C1", "C2", "C3", "C4", "C5", "C6"])])
    nao_civil = _write(tmp_path / "nao_civil.csv", [{"company_id": "C4"}])
    return coleta, docs, tmp_path / "pdfs", nao_civil


def test_catalog_checks_every_pdf_and_lists_what_stays_out(tmp_path):
    coleta, docs, pdfs, nao_civil = _inputs(tmp_path)
    catalog, fora = ebitda_divulgado.montar(coleta, docs, pdfs, "2026-12-06", ["C4"])
    assert [r["company_id"] for r in catalog["records"]] == ["C1", "C2"]
    assert {f["company_id"]: f["causa"] for f in fora} == {"C3": "pdf_nao_encontrado", "C4": "exercicio_nao_civil",
                                                           "C5": "falta_na_coleta:sem_ebitda", "C6": "sem_ebitda_sem_ajuste",
                                                           "C7": "sem_data_de_entrega"}
    loaded = DisclosedValues(catalog)
    hit = loaded.for_period("C1", True, "2022-01-01", "2022-12-31", "2023-03-01")
    assert hit.value == Decimal("105000") and not hit.reasons
    assert loaded.for_period("C1", True, "2022-01-01", "2022-12-31", "2023-02-28") is None  # entregue depois do corte
    strict = loaded.for_period("C1", True, "2022-01-01", "2022-12-31", "2023-03-01", proofs=["declarado"])
    assert strict.value is None and "external_disclosure_proof_not_accepted" in strict.reasons


def test_command_writes_catalog_manifest_and_refuses_existing_output(tmp_path):
    coleta, docs, pdfs, nao_civil = _inputs(tmp_path)
    parser = argparse.ArgumentParser()
    update_arguments(parser)
    args = parser.parse_args(["ebitda-divulgado", "t", "--coleta", str(coleta), "--documentos", str(docs), "--pdfs", str(pdfs),
                              "--revisado-em", "2026-12-06", "--saida", str(tmp_path / "saida"), "--exercicio-nao-civil", str(nao_civil)])
    manifest = update.disclosed_ebitda(args)
    assert manifest["registros"] == 2 and manifest["fora"] == 5
    catalog = json.loads((tmp_path / "saida" / ebitda_divulgado.CATALOG).read_text(encoding="utf-8"))
    assert manifest["catalogo_sha256"] == DisclosedValues(catalog).digest
    with pytest.raises(SystemExit):
        update.disclosed_ebitda(args)
    with pytest.raises(SystemExit, match="ebitda-divulgado pede"):
        update.disclosed_ebitda(parser.parse_args(["ebitda-divulgado", "t", "--coleta", str(coleta)]))
    with pytest.raises(SystemExit, match="só vale em ebitda-divulgado"):
        update.run(parser.parse_args(["preparar", "t", "--coleta", str(coleta)]))
    with pytest.raises(SystemExit, match="não vale em ebitda-divulgado"):
        update.disclosed_ebitda(parser.parse_args(["ebitda-divulgado", "t", "--coleta", str(coleta), "--documentos", str(docs),
                                                   "--pdfs", str(pdfs), "--revisado-em", "2026-12-06", "--saida", str(tmp_path / "s2"),
                                                   "--regras", "x"]))


def test_prepare_needs_judge_dictionary_and_catalog_together(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    (tmp_path / "juiz.json").write_text(json.dumps({"version": "j", "disclosed_ebitda_judge": {"enabled": True}}), encoding="utf8")
    (tmp_path / "sem.json").write_text(json.dumps({"version": "s"}), encoding="utf8")
    with pytest.raises(ValueError, match="juiz do EBITDA divulgado"):
        update.prepare("x", root=tmp_path, dictionary=tmp_path / "juiz.json")
    with pytest.raises(ValueError, match="juiz do EBITDA divulgado"):
        update.prepare("x", root=tmp_path, dictionary=tmp_path / "sem.json", disclosed_judge=tmp_path / "c.json")
    with pytest.raises(ValueError, match="juiz do EBITDA divulgado"):
        update.prepare("x", root=tmp_path, disclosed_judge=tmp_path / "c.json")
    # o último recurso (D9 revista em 08/12/2026) lê o mesmo catálogo
    (tmp_path / "recurso.json").write_text(json.dumps({"version": "r", "disclosed_ebitda_last_resort": {"enabled": True}}), encoding="utf8")
    with pytest.raises(ValueError, match="juiz do EBITDA divulgado"):
        update.prepare("x", root=tmp_path, dictionary=tmp_path / "recurso.json")
    assert not (tmp_path / "motor").exists()


def test_catalog_goes_to_the_inputs_and_both_current_configurations(tmp_path):
    from types import SimpleNamespace

    coleta, docs, pdfs, _ = _inputs(tmp_path)
    catalog, _ = ebitda_divulgado.montar(coleta, docs, pdfs, "2026-12-06")
    (tmp_path / "c.json").write_text(json.dumps(catalog), encoding="utf8")
    configs, inputs = tmp_path / "configs", tmp_path / "insumos"
    configs.mkdir()
    inputs.mkdir()
    for name in ["current_config_v17.json", "current_config_v17_reapresentado.json", "basic_config_v17.json"]:
        (configs / name).write_text(json.dumps({"dictionary": "d"}), encoding="utf8")
    receipt = update._disclosed_judge(SimpleNamespace(configs=configs), inputs, tmp_path / "c.json")
    assert receipt["registros"] == 3 and receipt["digest"] == DisclosedValues(catalog).digest
    target = str(inputs / "catalogo_ebitda_divulgado.json")
    for name in ["current_config_v17.json", "current_config_v17_reapresentado.json"]:
        assert json.loads((configs / name).read_text("utf8"))["disclosed_ebitda_judge"] == target
    assert "disclosed_ebitda_judge" not in json.loads((configs / "basic_config_v17.json").read_text("utf8"))
