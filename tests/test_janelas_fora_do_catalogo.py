"""As regras das janelas que a busca de erros de conta propôs fora do catálogo (25/12/2026)."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/janelas_fora_do_catalogo_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_janelas", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def catalogo():
    return json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, catalogo):
    assert [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)] == gerador.regras()


def test_uma_linha_so_tem_uma_regra_e_as_substituidas_sairam(gerador, catalogo):
    ids = [r["match"]["canonical_id"] for r in catalogo if r["match"].get("canonical_id")]
    assert len(ids) == len(set(ids)) and not any(gerador.sai(r) for r in catalogo)


@pytest.mark.parametrize("mudanca", [{"individual": "1"}, {"minoritarios": "5000000"}, {"publicado": "1000"}])
def test_o_criterio_das_partes_em_zero_nao_vale_sem_a_prova(gerador, mudanca):
    r = {"criterio": "ZERO", "account_code": "3.11.01", "total": "8000000", "individual": "8000000", "minoritarios": "0", "publicado": "0", "prova": ""}
    assert gerador.pelo_criterio(r) == 8000000 and gerador.pelo_criterio(r | mudanca) is None


def test_o_sinal_trocado_pede_que_a_diferenca_seja_a_parte_dos_minoritarios(gerador):
    r = {"criterio": "SINAL", "account_code": "3.11.02", "total": "-81073000", "individual": "-79655000", "minoritarios": "1418000", "publicado": "1418000", "prova": ""}
    assert gerador.pelo_criterio(r) == -1418000 and gerador.pelo_criterio(r | {"minoritarios": "2418000"}) is None and gerador.pelo_criterio(r | {"minoritarios": "-1418000"}) is None


def test_a_soma_do_caixa_da_cesp_nao_muda_e_vale_desde_a_entrega(gerador):
    """CESP 12/2021: caixa e aplicações somam o mesmo antes e depois; só a divisão entre os dois estava errada."""
    regras = [r for r in gerador.regras() if r["match"]["document_id"] == "113047" and r["match"]["statement_type"] == "BPA" and r["match"]["consolidated"]]
    total = {c: r for r in regras for c in [r["match"]["account_code"]] if c in ("1.01.01", "1.01.02")}
    assert sum(int(r["expected_normalized_value"]) for r in total.values()) == sum(int(r["corrected_value"]) for r in total.values()) == 505982000
    assert total["1.01.01"]["corrected_value"] == "428231000" and {r["evidence_available_date"] for r in regras} == {"2022-03-28"}


def test_a_prova_que_so_existe_num_documento_posterior_da_a_data(gerador):
    datas = {(r["match"]["document_id"], r["evidence_available_date"]) for r in gerador.regras() if r["match"]["document_id"] in ("48489", "147771", "121881")}
    assert datas == {("48489", "2015-08-14"), ("147771", "2025-08-15"), ("121881", "2023-11-14")}


def test_o_publicado_que_fecha_com_os_acumulados_nao_tem_o_sinal_corrigido(catalogo):
    """019615, 2T10: as partes publicadas são o semestre menos o primeiro trimestre, e a individual não serve de prova nessa companhia."""
    assert not [r for r in catalogo if r["match"].get("document_id") == "16155" and r["match"].get("start_date") == "2010-04-01" and r["match"].get("account_code") in ("3.11.01", "3.11.02")]


def test_a_receita_bruta_menos_a_liquida_nao_vira_receita(catalogo):
    """009989, 2T13: o semestre está em receita bruta e o primeiro trimestre, em líquida. A diferença não é receita, e o trimestre fica como publicado."""
    assert not [r for r in catalogo if r["match"].get("company_id") == "BR_CVM_009989" and r["match"].get("start_date") == "2013-04-01" and r["match"].get("account_code") in ("3.01", "3.02")]


def test_as_partes_da_027693_somam_o_lucro_publicado(gerador):
    partes = [int(r["corrected_value"]) for r in gerador.regras() if (r["match"]["document_id"], r["match"]["start_date"]) == ("143189", "2023-07-01")]
    assert len(partes) == 2 and sum(partes) == 32505000


def test_na_011223_os_controladores_vem_da_individual_e_os_minoritarios_ficam_vazios(gerador):
    """O total do segundo trimestre carrega os minoritários omitidos no primeiro: o resto dele não prova a parte."""
    certo = {(r["match"]["start_date"], r["match"]["account_code"]): r.get("corrected_value") for r in gerador.regras() if r["match"]["document_id"] == "163164"}
    assert certo == {("2026-04-01", "3.11.01"): "59535000", ("2026-04-01", "3.11.02"): None, ("2025-04-01", "3.11.01"): "-37035000", ("2025-04-01", "3.11.02"): None}


def test_a_janela_na_base_nova_fecha_e_guarda_o_lucro_final():
    """A operação descontinuada muda de lugar, e o lucro final é o publicado: as contas corrigidas somam entre si e vão da continuada (3.09) à descontinuada (3.10)."""
    janelas = {}
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        for r in csv.DictReader(arquivo):
            if "base que o ano não usa mais" in r["prova"]:
                janelas.setdefault((r["document_id"], r["start_date"], r["end_date"]), {})[r["account_code"]] = (int(r["publicado"]), int(r["certo"]))
    assert len(janelas) == 26
    for contas in janelas.values():
        muda = {k: certo - publicado for k, (publicado, certo) in contas.items()}
        assert abs(muda["3.09"] + muda["3.10"]) <= 1000 and abs(muda["3.05"] - muda.get("3.03", 0) - muda["3.04"]) <= 1000
        assert abs(muda["3.07"] - muda["3.05"] - muda.get("3.06", 0)) <= 1000 and abs(muda["3.10"] - muda.get("3.10.01", 0) - muda.get("3.10.02", 0)) <= 1000


def quadro(receita, bruto, ebit, continuada, descontinuada):
    return dict(zip(("3.01", "3.03", "3.05", "3.09", "3.10", "3.11"), (receita, bruto, ebit, continuada, descontinuada, continuada + descontinuada)))


@pytest.mark.parametrize("troca, achados", [
    ({}, 1),
    ({"comparativa": quadro(100, 50, 70, 60, 0)}, 0),  # o comparativo já vem na base nova
    ({"ano": quadro(400, 200, 130, 100, 50)}, 0),  # o ano voltou à base antiga
    ({"seguinte": quadro(100, 50, 20, 10, 20)}, 0),  # o ano seguinte está na base antiga
    ({"semestre": quadro(200, 100, 90, 70, 0)}, 0),  # o lucro final também mudou: não é troca de lugar
])
def test_a_busca_da_base_antiga_pede_todos_os_criterios(troca, achados):
    spec = importlib.util.spec_from_file_location("procurar_base_antiga", PASTA / "procurar_base_antiga.py")
    busca = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(busca)
    q = {"semestre": quadro(200, 100, 100, 80, 0), "ano": quadro(400, 200, 180, 150, 0), "comparativa": quadro(100, 50, 20, 10, 50), "seguinte": quadro(100, 50, 40, 30, 0)} | troca
    proprias = {("000001", True, *janela): v for janela, v in {("2020-01-01", "2020-03-31"): quadro(100, 50, 20, 10, 50), ("2020-04-01", "2020-06-30"): quadro(100, 50, 30, 20, 0),
                ("2020-01-01", "2020-06-30"): q["semestre"], ("2020-01-01", "2020-09-30"): quadro(300, 150, 140, 110, 0), ("2020-01-01", "2020-12-31"): q["ano"],
                ("2021-01-01", "2021-03-31"): q["seguinte"], ("2021-04-01", "2021-06-30"): quadro(100, 50, 40, 30, 0),
                ("2021-01-01", "2021-06-30"): quadro(200, 100, 80, 60, 0)}.items()}
    achado = list(busca.casos(proprias, {("000001", True, "2020-01-01", "2020-03-31"): q["comparativa"]}))
    assert len(achado) == achados and (not achado or achado[0][3:6] == ("3.05", "20", "70"))
    # a DFP do ano refaz o anterior sem a operação: o mesmo período dele também precisa ir à base nova
    chave = ("000001", True, "2019-01-01", "2019-12-31")
    comparativas = {("000001", True, "2020-01-01", "2020-03-31"): q["comparativa"], chave: quadro(400, 200, 100, 90, 20)}
    for original, marca in ((quadro(400, 200, 120, 110, 0), True), (comparativas[chave], False)):
        assert [caso[-1] for caso in busca.casos(proprias | {chave: original}, comparativas)] == [marca] * achados


def test_o_ano_anterior_da_020028_acompanha_desde_a_dfp_que_o_reapresenta(gerador):
    regras = [r for r in gerador.regras() if r["match"]["company_id"] == "BR_CVM_020028" and r["match"]["end_date"] in ("2015-03-31", "2015-06-30") and r["match"]["account_code"] == "3.05"]
    assert {(r["match"]["start_date"], r["match"]["end_date"], r["corrected_value"]) for r in regras} == {
        ("2015-01-01", "2015-03-31", "46866000"), ("2015-04-01", "2015-06-30", "47723000"), ("2015-01-01", "2015-06-30", "94589000")}
    assert len(regras) == 10 and {r["evidence_available_date"] for r in regras} == {"2017-03-10"}


def test_a_008575_fica_com_a_soma_dos_trimestres_e_sem_regra_de_conta(gerador):
    excecoes = json.loads((ROOT / "versionado/live/quebras_excecoes.json").read_text("utf8"))["excecoes"]
    assert [(e["reference_date"], e["action"], "visoes" in e) for e in excecoes if e["company_id"] == "BR_CVM_008575"] == [("2018-03-31", "keep_sum", False)]
    assert not [r for r in gerador.regras() if r["match"]["company_id"] == "BR_CVM_008575" and "base que o ano não usa mais" in json.dumps(r, ensure_ascii=False)]
