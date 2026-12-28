"""As receitas de companhias da base com valor provado na leitura das 419 colunas (28/12/2026)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/receitas_provadas_20261228"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_receitas", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def catalogo():
    return json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, catalogo):
    assert [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)] == gerador.regras()


def test_uma_linha_so_tem_uma_regra(catalogo):
    ids = [r["match"]["canonical_id"] for r in catalogo if r["match"].get("canonical_id")]
    assert len(ids) == len(set(ids))


def test_a_receita_e_o_custo_mudam_juntos(gerador):
    janelas = gerador.conferir(gerador.linhas())
    assert len(janelas) == 39
    for muda in janelas.values():
        assert muda["3.01"] == -muda["3.02"] != 0


@pytest.mark.parametrize("conta", ["3.02", "3.02.01"])
def test_a_linha_que_muda_o_resultado_bruto_ou_larga_a_subconta_e_recusada(gerador, conta):
    linhas = gerador.linhas()
    alvo = next(r for r in linhas if r["document_id"] == "130049" and r["account_code"] == conta)
    alvo["certo"] = str(int(alvo["certo"]) + 1000)
    with pytest.raises(SystemExit, match="130049"):
        gerador.conferir(linhas)


def test_os_nove_meses_da_minupar_sao_o_semestre_mais_o_trimestre(gerador):
    """013765: com os dois corrigidos, os nove meses de 2016 menos o trimestre dão o semestre líquido, 100.660."""
    certo = {r["start_date"]: int(r["certo"]) for r in gerador.linhas() if r["document_id"] == "70142" and r["account_code"] == "3.01" and r["end_date"] == "2016-09-30"}
    assert certo["2016-01-01"] - certo["2016-07-01"] == 100660000


def test_a_minupar_fecha_na_receita_liquida_em_2017_e_2018(gerador):
    """013765: em cada documento o acumulado é o anterior mais o trimestre, e a mesma janela tem o mesmo valor em todos."""
    certo = {}
    for r in gerador.linhas():
        if r["company_id"] == "BR_CVM_013765" and r["end_date"] > "2017":
            assert certo.setdefault((r["account_code"], r["start_date"], r["end_date"]), int(r["certo"])) == int(r["certo"])
    for conta in ("3.01", "3.02"):
        for ano in (2017, 2018):
            primeiro, semestre, nove = (certo[conta, f"{ano}-01-01", f"{ano}-{fim}"] for fim in ("03-31", "06-30", "09-30"))
            assert semestre - primeiro == certo[conta, f"{ano}-04-01", f"{ano}-06-30"]
            assert nove - semestre == certo[conta, f"{ano}-07-01", f"{ano}-09-30"]


def test_as_duas_contas_dos_doze_meses_da_prio_dao_o_mesmo(gerador):
    """022187, 06/2012: o ano de 2011 (9.937) menos o semestre de 2011 mais o de 2012 é a soma dos quatro trimestres (640, 1.630, 3.150 e o 2T12)."""
    certo = {(r["start_date"], r["end_date"]): int(r["certo"]) for r in gerador.linhas() if r["company_id"] == "BR_CVM_022187" and r["account_code"] == "3.01"}
    assert 9937000 - certo["2011-01-01", "2011-06-30"] + certo["2012-01-01", "2012-06-30"] == 640000 + 1630000 + 3150000 + certo["2012-04-01", "2012-06-30"] == 5408000
    for ano in (2010, 2011):
        assert certo[f"{ano}-01-01", f"{ano}-03-31"] + certo[f"{ano}-04-01", f"{ano}-06-30"] == certo[f"{ano}-01-01", f"{ano}-06-30"]


def test_a_marca_das_regras_esta_no_arquivo_de_release(gerador):
    regra = json.loads((ROOT / "versionado/live/regras_release/janelas_fora_do_catalogo_20261225.json").read_text("utf8"))
    assert any(gerador.PREFIXO.startswith(marca) for marca in regra["marcas"])
