"""As regras TOTAL_IS_OWNERS_SHARE_ de regras_curadas.json (versionado/audits/total_da_individual_20261225)."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/total_da_individual_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_total_da_individual", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def catalogo(gerador):
    return json.loads(gerador.REGRAS.read_text("utf8"))["rules"]


@pytest.fixture(scope="module")
def novas(gerador):
    """As regras que a leitura gera sozinha. No catálogo, as da BHG deram lugar às de minoritarios_no_operacional_20261225, que provam o total."""
    return gerador.regras(set())


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, catalogo):
    outras = {r["match"].get("canonical_id") for r in catalogo if not r["rule_id"].startswith(gerador.PREFIXO)}
    assert gerador.regras(outras) == [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)]


def test_cada_linha_continua_com_regra_no_catalogo(catalogo, novas):
    """A linha que não tem mais a regra daqui é a que a leitura seguinte trata, com os mesmos controladores."""
    por_linha = {r["match"].get("canonical_id"): r for r in catalogo}
    for r in novas:
        agora = por_linha.get(r["match"]["canonical_id"])
        assert agora is not None, r["rule_id"]
        if r["action"] == "correct" and r["match"]["account_code"] == "3.11.01":
            assert abs(Decimal(agora["corrected_value"]) - Decimal(r["corrected_value"])) <= 2000


def test_o_total_sai_vazio_e_os_controladores_disponiveis(catalogo, novas):
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                       "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"],
                       "quality_status": "available"} for r in csv.DictReader(arquivo) if r["statement_type"] == "DRE" and r["analytic_value"]]
    ids = {r["canonical_id"] for r in linhas}
    contas = AccountingControls({"rules": novas + [r for r in catalogo if r["match"].get("canonical_id") in ids - {n["match"]["canonical_id"] for n in novas} and not r["rule_id"].startswith("NCI_IN_OPERATING")]}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    tratadas = {r["canonical_id"]: r for r in contas.to_dicts()}
    for r in novas:
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "restrict":
            assert linha["quality_status"] == "documentary_restriction" and linha["analytic_value"] is None
        else:
            assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"]), r["source_location"]


def test_so_o_total_que_tres_quadros_trazem_e_corrigido(novas):
    """O ITR 03/2014 (37170) publica trocado o 1T13, que o ITR 03/2013 trouxe certo; nos outros, os quadros discordam."""
    totais = {r["match"]["document_id"]: r.get("corrected_value") for r in novas if r["match"]["account_code"] == "3.11"}
    assert totais == {"15234": None, "20521": None, "31011": None, "32618": None, "37170": "-4093000", "40518": None, "42409": None}
    assert {r["corrected_value"] for r in novas if r["match"]["document_id"] == "37170"} == {"-488000", "-4093000", "-3919000", "-174000"}


CONTAS = {("True", "DRE", "3.08"): -30, ("True", "DRE", "3.11"): 100, ("True", "DRE", "3.11.01"): 80, ("True", "DRE", "3.11.02"): 20, ("False", "DRE", "3.11"): 100,
          ("True", "DFC_MI", "6.01.01.01"): 110, ("True", "DVA", "7.08.04"): 80, ("True", "DMPL", "5.05.01"): 80}


def quadros(contas):
    return {k: {"analytic_value": "" if v is None else str(v * 1_000_000)} for k, v in contas.items()}


@pytest.mark.parametrize("troca,provado", [({}, True), ({("True", "DVA", "7.08.04"): 120}, False), ({("True", "DMPL", "5.05.01"): None}, False)])
def test_o_total_precisa_dos_tres_quadros(gerador, troca, provado):
    assert gerador.ler_acumulado(quadros(CONTAS | troca))[0]["provado"] is provado


@pytest.mark.parametrize("troca,motivo", [
    ({("False", "DRE", "3.11"): 80}, "o_total_nao_e_o_da_individual"),
    ({("True", "DRE", "3.11.01"): 100, ("True", "DRE", "3.11.02"): 0}, "o_total_nao_e_o_da_individual"),
    ({("True", "DFC_MI", "6.01.01.01"): 130}, "o_fluxo_de_caixa_nao_desmente"),
    ({("True", "DRE", "3.11.01"): 99.5, ("True", "DRE", "3.11.02"): 0.5}, "diferenca_abaixo_de_1%"),
])
def test_sem_o_erro_nada_muda(gerador, troca, motivo):
    contas = CONTAS | troca
    if motivo.startswith("diferenca"):
        contas = {k: v * 1000 if v is not None else v for k, v in contas.items()}
    assert gerador.ler_acumulado(quadros(contas)) == (None, motivo)
