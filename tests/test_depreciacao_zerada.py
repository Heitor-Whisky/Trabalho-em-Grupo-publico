"""As regras DVA_DEPRECIATION_ZEROED_ de regras_curadas.json (versionado/audits/depreciacao_zerada_20261225)."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/depreciacao_zerada_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_depreciacao", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador):
    gravadas = [r for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"] if r["rule_id"].startswith(gerador.PREFIXO)]
    assert gravadas == gerador.regras() and len(gravadas) > 500


def test_o_motor_le_a_depreciacao_corrigida(gerador):
    """019305, DFP 2021: o total de −11.624 mil vai à depreciação, que o fluxo de caixa confirma."""
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    fonte = [r for r in gerador.ler("linhas.csv") if r["company_id"] == "BR_CVM_019305" and r["consolidated"] == "True"]
    linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": True, "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                   "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "DFP", "reference_date": r["end_date"]} for r in fonte]
    regras = [r for r in gerador.regras() if r["match"]["company_id"] == "BR_CVM_019305" and r["match"]["consolidated"]]
    contas = AccountingControls({"rules": regras}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"].to_dicts()
    certas = [r for r in contas if r["account_code"] == "7.04.01" and r["start_date"] == "2021-01-01" and r["end_date"] == "2021-12-31"]
    assert certas and all(r["quality_status"] == "available" and Decimal(str(r["analytic_value"])) == -11624000 for r in certas)


def test_os_doze_meses_da_cesp_usam_a_conta_de_baixo_com_nome_de_depreciacao(gerador):
    """002577, 09/2023: 404.119 (DFP 2022, 123595) + 292.849 − 307.980 = 388.988 mil. O total dos nove meses de 2022 inclui 8.209 de contratos de energia."""
    certo = {r["match"]["end_date"]: Decimal(r["corrected_value"]) for r in gerador.regras() if r["match"]["document_id"] == "131724" and r["match"]["consolidated"]}
    assert certo == {"2022-09-30": -307980000, "2023-09-30": -292849000}
    assert -(-404119000 + certo["2023-09-30"] - certo["2022-09-30"]) == 388988000


def linha(conta, valor, nome="Outras"):
    return {"account_code": conta, "account_name": nome, "analytic_value": valor, "document_id": "1", "filing_date": "2020-03-01", "start_date": "2019-01-01", "end_date": "2019-12-31"}


def prova(valor, entregue="2020-03-01"):
    return {"canonical_id": "x", "prova": "a", "documento": "2", "entregue": entregue, "consolidado": "True", "quadro": "DFC_MI", "conta": "6.01.01.02", "nome": "Depreciação", "valor": valor}


def test_sem_prova_fica_vazia_so_se_nada_mais_explica_o_total(gerador):
    janela = {"7.04": linha("7.04", "-500000"), "7.04.01": linha("7.04.01", "0")}
    assert gerador.corrigir(janela, [])[0] == "restrict"
    assert gerador.corrigir(janela, [prova("900000")])[0] == "restrict"
    assert gerador.corrigir(janela | {"7.04.02": linha("7.04.02", "-500000")}, []) is None
    assert gerador.corrigir(janela, [prova("300000"), prova("200000", "2021-03-01") | {"prova": "b"}])[0] == "restrict"  # provas diferentes não se somam


def test_a_conta_de_baixo_com_nome_de_depreciacao_da_o_valor(gerador):
    janela = {"7.04": linha("7.04", "-299000"), "7.04.01": linha("7.04.01", "0"), "7.04.02": linha("7.04.02", "-299000"), "7.04.02.01": linha("7.04.02.01", "8000", "Contratos de energia"),
              "7.04.02.02": linha("7.04.02.02", "-307000", "Depreciação e amortização")}
    assert gerador.corrigir(janela, [prova("307000")])[:2] == ("correct", -307000)
    assert gerador.corrigir(janela, [prova("299000")])[0] == "restrict"  # a prova é do valor da conta, não do total
    assert gerador.corrigir(janela, [])[0] == "restrict"


def test_a_prova_posterior_so_corrige_se_nada_desmente_o_zero_na_entrega(gerador):
    janela = {"7.04": linha("7.04", "500000"), "7.04.01": linha("7.04.01", "0")}
    assert gerador.corrigir(janela, [prova("500000", "2021-03-01")])[::3] == ("restrict", "2020-03-01")
    outras = janela | {"7.04.02": linha("7.04.02", "500000")}
    assert gerador.corrigir(outras, [prova("500000", "2021-03-01")])[::3] == ("correct", "2021-03-01")


def test_o_valor_entra_negativo_e_as_linhas_da_mesma_demonstracao_somam(gerador):
    janela = {"7.04": linha("7.04", "500000"), "7.04.01": linha("7.04.01", "0")}
    assert gerador.corrigir(janela, [prova("300000"), prova("200000")])[:2] == ("correct", -500000)
