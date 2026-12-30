"""As regras da dívida em que a conta-mãe e as contas abaixo dela se desmentem (28/12/2026)."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/divida_mae_e_filhas_20261228"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_divida_mae_e_filhas", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def linhas():
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador):
    catalogo = json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]
    assert [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)] == gerador.regras()


def test_o_valor_provado_passa_pelos_controles_do_motor(gerador, linhas):
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    contas = [{k: r[k] for k in ("company_id", "document_id", "account_code", "scale", "end_date", "exercise_order", "canonical_id", "source_sha256")}
              | {"filing_version": int(r["filing_version"]), "statement_type": "BPP", "consolidated": True, "currency": "REAL", "equity_column": None, "start_date": None,
                 "analytic_value": Decimal(r["publicado"]), "value_original_canonical": Decimal(r["publicado"]) / 1000, "document_type": "ITR", "reference_date": r["end_date"],
                 "quality_status": "available"} for r in linhas]
    regras = gerador.regras()
    quadro = pl.DataFrame(contas, infer_schema_length=None).with_columns(pl.col("start_date").cast(pl.String), pl.col("equity_column").cast(pl.String))
    tratadas = {r["canonical_id"]: r for r in AccountingControls({"rules": regras}, politica).transform(quadro)["accounts"].to_dicts()}
    for r in regras:
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]] and linha["quality_status"] == "available"
        assert Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"])


@pytest.mark.parametrize("criterio, valor, mudancas", [
    ("MAE", 100569000, [{"mae_individual": "98763000"}, {"arrendamento": "0"}, {"publicado": "1000"}]),  # a individual não confirma; as parcelas já somam a mãe; a linha lida não é a mãe
    ("FILHA", 3986020000, [{"debentures": "0"}, {"netas": "0"}, {"netas": "3986021000"}, {"publicado": "1000"}]),  # nada ao lado; sem contas abaixo; não fecham com a mãe
    ("NOTA", 2099076000, [{"debentures_prova": "0"}, {"emprestimos_prova": "2099077000"}, {"debentures": "1000"}, {"publicado": "0"}]),  # a nota não separa; não soma a linha; já há debêntures; linha trocada
    ("DOCUMENTO", 33000, [{"arrendamento": "1000"}, {"emprestimos_prova": "0"}]),  # as parcelas não dão a mãe; o outro documento também não separa
])
def test_o_criterio_nao_vale_sem_a_prova(gerador, linhas, criterio, valor, mudancas):
    r = next(x for x in linhas if x["criterio"] == criterio)
    assert gerador.certo(r) == valor and [gerador.certo(r | m) for m in mudancas] == [None] * len(mudancas)


def test_a_regra_provada_por_outro_documento_vale_desde_a_entrega_dele(gerador, linhas):
    datas = {r["document_id"]: (r["filing_date"], gerador.regra(r)["evidence_available_date"]) for r in linhas if r["criterio"] == "DOCUMENTO"}
    assert datas["112292"] == ("2022-03-08", "2022-05-05")  # o ITR 03/2022 é posterior à DFP 2021
    assert datas["155032"] == ("2026-03-03", "2026-03-03")  # a DFP 2024 já existia
