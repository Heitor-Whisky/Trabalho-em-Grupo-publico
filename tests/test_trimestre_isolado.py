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


@pytest.mark.parametrize(("inicio", "certo"), [("2022-07-01", "21403000"), ("2021-07-01", "52820000")])
def test_a_valid_recebe_o_trimestre_certo_nas_duas_colunas(gerador, inicio, certo):
    """A operação descontinuada ficou de fora do trimestre e do comparativo dele; a soma dos sócios traz o lucro certo nos dois."""
    valid = {r["match"]["account_code"]: r for r in gerador.regras() if (r["match"]["document_id"], r["match"]["start_date"]) == ("121442", inicio)}
    assert valid["3.11"]["corrected_value"] == certo and valid["3.11"]["evidence_available_date"] == "2022-11-08"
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
    minoritarios = gerador.ler("minoritarios.csv")
    # O resultado operacional sai do acumulado que só o documento 132613 corrige: vale desde a entrega dele.
    assert {(x[0]["account_code"] == "3.05", x[4]) for x in gerador.corrigir(caso, *dados, frozenset(), minoritarios)} == {(False, "2022-11-11"), (True, "2023-11-14")}
    assert {x[4] for x in gerador.corrigir(caso, *dados, {"120018"}, minoritarios)} == {"2023-11-14"}
    assert {x[4] for x in gerador.corrigir(caso, *dados)} == {"2023-11-14"}  # sem a mutação nem o balanço, a conta só repete a diferença


def test_a_unica_prova_posterior_da_a_data(gerador):
    adiadas = {(r["match"]["document_id"], r["evidence_available_date"]) for r in gerador.regras()
               if r["evidence_available_date"] > next(x["filing_date"] for x in gerador.ler("linhas.csv") if x["document_id"] == r["match"]["document_id"])}
    assert adiadas == {("130505", "2024-08-13"), ("121935", "2023-11-03"), ("20256", "2013-08-12"), ("68105", "2017-11-14"), ("17599", "2012-11-12"),
                       ("81044", "2019-08-19"), ("86877", "2020-08-14"), ("96111", "2021-08-12"), ("150778", "2026-08-14"),
                       ("121881", "2023-11-14"), ("132432", "2024-11-14")}  # nas duas últimas, só o resultado operacional: a prova que corrige o acumulado é posterior


def test_sem_segunda_prova_o_trimestre_fica_vazio(gerador):
    """Nordon 3T25: o semestre foi reapresentado antes do documento, e nada confirma a diferença."""
    nordon = [r for r in gerador.regras() if r["match"]["document_id"] == "162698"]
    assert {r["match"]["account_code"] for r in nordon} == {"3.07", "3.08", "3.09", "3.10", "3.11"} and {r["action"] for r in nordon} == {"restrict"}
    assert "160606" in nordon[0]["source_location"]


def test_com_os_nao_controladores_desmentidos_so_os_controladores_tem_prova(gerador):
    """Springer 2T15: o primeiro trimestre traz −2.559 de não controladores, e a mutação e o balanço dele não confirmam."""
    springer = {r["match"]["account_code"]: r for r in gerador.regras() if r["match"]["document_id"] == "50045"}
    assert {c: r.get("corrected_value") for c, r in springer.items() if r["action"] == "correct"} == {"3.11.01": "-2325000"}
    assert {c for c, r in springer.items() if r["action"] == "restrict"} == {"3.07", "3.08", "3.09", "3.10", "3.11", "3.11.02"}


def test_a_divisao_vem_do_documento_que_prova_o_trimestre(gerador):
    """Alphaville 2T20: a individual repete o erro do consolidado, e o ITR do ano seguinte traz o trimestre e a divisão certos."""
    regras = {r["match"]["account_code"]: r for r in gerador.regras() if r["match"]["document_id"] == "96111"}
    assert [regras[c]["corrected_value"] for c in ("3.11", "3.05", "3.11.01", "3.11.02")] == ["-116312000", "-92884000", "-56625000", "-59687000"]
    assert {r["evidence_available_date"] for r in regras.values()} == {"2021-08-12"}


def test_a_sondotecnica_corrige_os_dois_trimestres_que_erram_em_sentido_oposto(gerador):
    lucro = {r["match"]["document_id"]: r["corrected_value"] for r in gerador.regras() if r["match"]["account_code"] == "3.11" and r["match"]["company_id"] == "BR_CVM_010880"}
    assert lucro.items() >= {"68105": "2310000", "77347": "2310000", "69996": "-2640000", "79219": "-2640000"}.items()


def test_o_mesmo_erro_sai_de_todas_as_linhas_da_coluna(gerador):
    """Iguatemi e JPSP 2T11: 25.004 mil a mais do EBIT ao lucro; a descontinuada do trimestre fica como publicada."""
    for documento, certos in {"20715": (198515, 145834, 73040, 72437), "20712": (153187, 98254, 32281, 31678)}.items():
        regras = {r["match"]["account_code"]: r.get("corrected_value") for r in gerador.regras() if r["match"]["document_id"] == documento}
        assert [regras[c] for c in ("3.05", "3.07", "3.09", "3.11")] == [f"{v}000" for v in certos] and "3.10" not in regras
