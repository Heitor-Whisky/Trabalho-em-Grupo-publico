"""As regras OWNERS_ de regras_curadas.json (versionado/audits/lucro_dos_controladores_20261224)."""
import importlib.util
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/lucro_dos_controladores_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_controladores", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_as_regras_gravadas_sao_as_que_saem_das_linhas_e_nenhuma_linha_tem_duas(gerador):
    todas = json.loads(gerador.REGRAS.read_text("utf8"))["rules"]
    gravadas = [r for r in todas if r["rule_id"].startswith(gerador.PREFIXOS)]
    assert gravadas == gerador.regras() and gravadas
    vezes = Counter(r["match"]["canonical_id"] for r in todas)
    assert {vezes[r["match"]["canonical_id"]] for r in gravadas} == {1}
    assert not {r["match"]["canonical_id"] for r in gravadas} & {r["canonical_id"] for r in gerador.ler("ja_tratadas.csv")}


def test_a_divisao_corrigida_soma_o_total_e_a_desmentida_fica_vazia_nas_duas_linhas(gerador):
    total = {(r["document_id"], r["start_date"], r["end_date"]): Decimal(r["analytic_value"]) for r in gerador.ler("linhas.csv")
             if r["consolidated"] == "True" and r["account_code"] == "3.11"}
    certo = {tuple(r["match"][k] for k in ("document_id", "start_date", "end_date")): Decimal(r["corrected_value"]) for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"]
             if r["action"] == "correct" and r["match"].get("account_code") == "3.11" and r["match"]["consolidated"]}
    janelas = defaultdict(dict)
    for r in gerador.regras():
        janelas[tuple(r["match"][k] for k in ("document_id", "start_date", "end_date"))][r["match"]["account_code"]] = r
    for chave, partes in janelas.items():
        assert set(partes) == {"3.11.01", "3.11.02"} and len({r["action"] for r in partes.values()}) == 1
        if partes["3.11.01"]["action"] == "correct":
            assert Decimal(partes["3.11.01"]["corrected_value"]) == certo.get(chave, total[chave]) != 0 and partes["3.11.02"]["corrected_value"] == "0"
        else:
            assert "corrected_value" not in partes["3.11.01"]
    assert janelas[("103629", "2020-07-01", "2021-03-31")]["3.11.01"]["corrected_value"] == "189763000"  # BrasilAgro, o caso que abriu a regra


def caso(minoritarios="0", individual="100000", segunda="100000"):
    base = {"document_id": "1", "filing_version": "1", "start_date": "2021-01-01", "end_date": "2021-03-31"}
    linha = lambda quadro, conta, escopo, valor: base | {"statement_type": quadro, "account_code": conta, "consolidated": escopo, "analytic_value": valor, "canonical_id": f"{conta}{escopo}"}
    return [linha("DRE", "3.11", "True", "100000"), linha("DRE", "3.11.01", "True", "0"), linha("DRE", "3.11.02", "True", segunda), linha("DRE", "3.11", "False", individual),
            linha("BPP", "2.03.09", "True", minoritarios)]


@pytest.mark.parametrize("linhas, tratadas, motivo", [
    (caso(), set(), "provada"),
    (caso(individual="102000"), set(), "provada"),
    (caso(individual="103000"), set(), "desmentida"),
    (caso(minoritarios="1000"), set(), "desmentida"),
    (caso()[:-1], set(), "desmentida"),
    (caso(minoritarios="1000", individual="0"), set(), "o lucro individual é zero"),
    (caso(segunda="90000"), set(), "3.11.02 não é o total"),
    (caso(), {"3.11.02True"}, "o catálogo da v17 já tem regra na linha"),
])
def test_so_a_janela_com_as_tres_provas_e_corrigida(gerador, linhas, tratadas, motivo):
    assert [m for m, _, _ in gerador.classificar(linhas, tratadas)] == [motivo]


def test_a_divisao_se_decide_sobre_o_total_corrigido_por_outra_regra(gerador):
    linhas = caso()
    linhas[0]["analytic_value"] = "80000"
    assert [m for m, _, _ in gerador.classificar(linhas, set())] == ["3.11.02 não é o total"]
    assert [m for m, _, _ in gerador.classificar(linhas, set(), totais={"3.11True": (Decimal(100000), "2021-05-10")})] == ["provada"]
    certas = {(r["match"]["start_date"], r["match"]["account_code"]): r["corrected_value"] for r in gerador.regras() if r["match"]["document_id"] == "140597"}
    assert certas == {("2023-01-01", "3.11.01"): "66621000", ("2023-01-01", "3.11.02"): "0", ("2023-04-01", "3.11.01"): "72167000", ("2023-04-01", "3.11.02"): "0"}


def test_a_janela_que_a_mutacao_do_patrimonio_prova_nao_fica_vazia_aqui(gerador):
    assert [m for m, _, _ in gerador.classificar(caso(individual="103000"), set(), {"3.11.01True"})] == ["a mutação do patrimônio prova a divisão"]
