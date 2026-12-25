"""As regras ISOLATED_QUARTER_ de regras_curadas.json (versionado/audits/trimestre_isolado_20261225)."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/trimestre_isolado_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_trimestre", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def curadas(gerador):
    return {r["match"]["canonical_id"]: r for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"]}


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, curadas):
    gravadas = [r for r in curadas.values() if r["rule_id"].startswith(gerador.PREFIXO)]
    assert gravadas == gerador.regras() and len(gravadas) > 0


def test_o_trimestre_e_a_diferenca_dos_acumulados_depois_dos_controles(gerador, curadas):
    """Com as regras, o lucro do trimestre passa pelos controles do motor e, somado ao acumulado anterior, dá o acumulado do documento."""
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    fonte = [r for r in gerador.ler("linhas.csv") if r["analytic_value"]]
    linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                   "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"]} for r in fonte]
    regras = [curadas[r["canonical_id"]] for r in fonte if r["canonical_id"] in curadas]
    contas = AccountingControls({"rules": regras}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    lucro = {(r["document_id"], str(r["consolidated"]), r["start_date"], r["end_date"]): r for r in contas.to_dicts() if r["account_code"] == "3.11"}
    antes = {(r["documento"], r["consolidado"], r["inicio"]): Decimal(r["valor"]) for r in gerador.ler("anteriores.csv") if r["conta"] == "3.11" and r["valor"]}
    casos = gerador.ler("casos.csv")
    for c in casos:
        if c["sem_prova"]:
            assert lucro[c["documento"], c["consolidado"], c["inicio"], c["fim"]]["quality_status"] == "documentary_restriction", c
            continue
        trimestre, acumulado = (lucro[c["documento"], c["consolidado"], inicio, c["fim"]] for inicio in (c["inicio"], c["inicio_do_acumulado"]))
        assert trimestre["quality_status"] == acumulado["quality_status"] == "available", c
        assert Decimal(str(trimestre["analytic_value"])) + antes[c["anterior"], c["consolidado"], c["inicio_do_acumulado"]] == Decimal(str(acumulado["analytic_value"])), c
    assert len(casos) > 25


def test_a_valid_recebe_o_trimestre_que_o_ano_seguinte_repete(gerador):
    valid = {r["match"]["account_code"]: r for r in gerador.regras() if r["match"]["document_id"] == "121442"}
    assert valid["3.11"]["corrected_value"] == "21403000" and valid["3.11"]["evidence_available_date"] == "2022-11-08"
    assert {c for c, r in valid.items() if r["action"] == "restrict"} == {"3.07", "3.08", "3.09", "3.10"}


def test_sem_a_segunda_prova_o_gerador_para(gerador, curadas):
    linhas, anteriores = gerador.ler("linhas.csv"), gerador.ler("anteriores.csv")
    caso = next(c for c in gerador.ler("casos.csv") if c["documento"] == "129676")  # a Prio, que só a outra demonstração confirma
    outras = {k: r for k, r in curadas.items() if not r["rule_id"].startswith(gerador.PREFIXO)}
    assert gerador.corrigir(caso, linhas, anteriores, gerador.ler("confirmacoes.csv"), outras)
    with pytest.raises(SystemExit, match="nada confirma"):
        gerador.corrigir(caso, linhas, anteriores, [], outras)


def test_a_individual_mais_os_nao_controladores_prova_na_entrega(gerador, curadas):
    """Cobrasma 3T22: −520.000 da individual e −14.637 dos não controladores dão os −534.637 da diferença; com a individual desmentida, a data volta à da outra demonstração."""
    caso = next(c for c in gerador.ler("casos.csv") if c["documento"] == "121881")
    outras = {k: r for k, r in curadas.items() if not r["rule_id"].startswith(gerador.PREFIXO)}
    dados = gerador.ler("linhas.csv"), gerador.ler("anteriores.csv"), gerador.ler("confirmacoes.csv"), outras
    assert {x[4] for x in gerador.corrigir(caso, *dados)} == {"2022-11-11"}
    assert {x[4] for x in gerador.corrigir(caso, *dados, {"120018"})} == {"2023-11-14"}


def test_a_unica_prova_posterior_da_a_data(gerador):
    adiadas = {(r["match"]["document_id"], r["evidence_available_date"]) for r in gerador.regras()
               if r["evidence_available_date"] > next(x["filing_date"] for x in gerador.ler("linhas.csv") if x["document_id"] == r["match"]["document_id"])}
    assert adiadas == {("130505", "2024-08-13"), ("121935", "2023-11-03"), ("20256", "2013-08-12")}


def test_sem_segunda_prova_o_trimestre_fica_vazio(gerador):
    """Nordon 3T25: o semestre foi reapresentado antes do documento, e nada confirma a diferença."""
    nordon = [r for r in gerador.regras() if r["match"]["document_id"] == "162698"]
    assert {r["match"]["account_code"] for r in nordon} == {"3.07", "3.08", "3.09", "3.10", "3.11"} and {r["action"] for r in nordon} == {"restrict"}
    assert "160606" in nordon[0]["source_location"]
