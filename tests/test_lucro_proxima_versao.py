"""As regras do lucro dos controladores para a versão seguinte da base (28/12/2026)."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/lucro_proxima_versao_20261228"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_lucro_proxima_versao", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def linhas():
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


@pytest.fixture(scope="module")
def catalogo():
    return json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, catalogo):
    assert [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)] == gerador.regras()


def test_o_valor_provado_passa_pelos_controles_do_motor(gerador, linhas):
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    contas = [{k: r[k] for k in ("company_id", "document_id", "account_code", "scale", "start_date", "end_date", "exercise_order", "canonical_id", "source_sha256")}
              | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "consolidated": True, "currency": "REAL", "equity_column": None,
                 "analytic_value": Decimal(r["publicado"]), "value_original_canonical": Decimal(r["publicado"]) / {"MIL": 1000, "UNIDADE": 1}[r["scale"]], "document_type": "ITR", "reference_date": r["end_date"],
                 "quality_status": "available"} for r in linhas]
    regras = gerador.regras()
    tratadas = {r["canonical_id"]: r for r in AccountingControls({"rules": regras}, politica).transform(pl.DataFrame(contas, infer_schema_length=None))["accounts"].to_dicts()}
    for r in regras:
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "restrict":
            assert linha["quality_status"] == "documentary_restriction" and linha["analytic_value"] is None
            continue
        assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"])


@pytest.mark.parametrize("mudanca", [{"individual": "7000000"}, {"minoritarios": "5000"}, {"publicado": "1000"}, {"account_code": "3.11.02"}, {"total": "0", "individual": "0"}])
def test_o_criterio_das_partes_em_zero_nao_vale_sem_a_prova(gerador, mudanca):
    r = {"criterio": "ZERO", "account_code": "3.11.01", "total": "8000000", "individual": "8000000", "minoritarios": "0", "publicado": "0"}
    assert gerador.certo(r) == 8000000 and gerador.certo(r | mudanca) is None


def test_as_partes_somam_o_total(gerador, linhas):
    """Biomm: o publicado era o resultado abrangente. Springer: a divisão muda e a soma, não."""
    certos = {(r["document_id"], r["account_code"]): gerador.certo(r) for r in linhas if r["criterio"] == "LEITURA"}
    assert certos == {("145888", "3.11.01"): -77238000, ("68239", "3.11.01"): -2930000, ("68239", "3.11.02"): -196000}
    assert certos["68239", "3.11.01"] + certos["68239", "3.11.02"] == -3038000 - 88000


def test_minoritarios_com_tres_valores_ficam_vazios_e_os_controladores_nao(gerador):
    """012572, 3T26: zero na DRE, −5 no resultado abrangente e 260 na mutação."""
    regras = [(r["match"]["account_code"], r["action"]) for r in gerador.regras() if r["match"]["document_id"] == "162640"]
    assert sorted(regras) == [("3.11.01", "correct")] * 2 + [("3.11.02", "restrict")] * 2


def test_a_escala_vem_da_linha(gerador):
    assert {r["match"]["scale"] for r in gerador.regras() if r["match"]["document_id"] == "162720"} == {"UNIDADE"}
