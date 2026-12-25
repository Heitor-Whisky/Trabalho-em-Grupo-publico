"""As regras das quatro leituras de 25/12/2026: minoritários dentro do resultado operacional, total contra a soma dos sócios, depreciação com sinal trocado ou omitida, e lucro da individual."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
AUDITORIAS = ROOT / "versionado/audits"
PASTAS = {"minoritarios": "minoritarios_no_operacional_20261225", "socios": "total_contra_socios_20261225", "depreciacao": "depreciacao_sinal_e_omitida_20261225",
          "individual": "lucro_da_individual_20261225"}


@pytest.fixture(scope="module")
def geradores():
    modulos = {}
    for nome, pasta in PASTAS.items():
        spec = importlib.util.spec_from_file_location(f"gerar_regras_{nome}", AUDITORIAS / pasta / "gerar_regras.py")
        modulos[nome] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulos[nome])
    return modulos


@pytest.fixture(scope="module")
def catalogo():
    return json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]


def prefixo(gerador):
    return getattr(gerador, "PREFIXO", None) or ((gerador.SINAL, gerador.OMITIDA) if hasattr(gerador, "SINAL") else (gerador.INDIVIDUAL, gerador.DIVISAO))


@pytest.mark.parametrize("nome", PASTAS)
def test_as_regras_gravadas_sao_as_que_saem_das_linhas(geradores, catalogo, nome):
    gerador = geradores[nome]
    novas = [r for r in catalogo if r["rule_id"].startswith(prefixo(gerador))]
    outras = [r for r in catalogo if not r["rule_id"].startswith(prefixo(gerador))]
    geradas = gerador.regras(outras if nome == "individual" else {r["match"].get("canonical_id") for r in outras})
    assert novas and (geradas[0] if isinstance(geradas, tuple) else geradas) == novas


@pytest.mark.parametrize("nome", PASTAS)
def test_o_valor_provado_passa_pelos_controles_do_motor(geradores, catalogo, nome):
    """Com todas as regras curadas dessas linhas, o valor certo sai disponível, e a conta sem prova sai vazia."""
    politica = json.loads((AUDITORIAS / "v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    with (AUDITORIAS / PASTAS[nome] / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                       "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"],
                       "quality_status": "available"} for r in csv.DictReader(arquivo) if r["statement_type"] == ("DVA" if nome == "depreciacao" else "DRE") and r["analytic_value"]]
    ids = {r["canonical_id"] for r in linhas}
    contas = AccountingControls({"rules": [r for r in catalogo if r["match"].get("canonical_id") in ids]}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    tratadas = {r["canonical_id"]: r for r in contas.to_dicts()}
    for r in (r for r in catalogo if r["rule_id"].startswith(prefixo(geradores[nome]))):
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "restrict":
            assert linha["quality_status"] == "documentary_restriction" and linha["analytic_value"] is None
        else:
            assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"]), r["source_location"]


def certo(catalogo, inicio_do_id, fim, inicio=None):
    return {r["match"]["account_code"]: None if r["action"] == "restrict" else int(Decimal(r["corrected_value"])) // 1000 for r in catalogo
            if r["rule_id"].startswith(inicio_do_id) and r["match"]["end_date"] == fim and (inicio is None or r["match"]["start_date"] == inicio)}


def test_casos_lidos_nos_documentos(catalogo):
    # Tecnisa, DFP 2010: valor adicionado e mutação trazem 228.129, e o EBIT publicado, 213.029, descontava os 28.081 dos minoritários.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_5495_", "2010-12-31") == {"3.05": 241110, "3.07": 270851, "3.09": 228129, "3.11": 228129, "3.11.02": 28081}
    # Hotéis Othon, nove meses de 2022: a conta mistura 157.538 de outros ganhos; o valor adicionado e a mutação dizem −2.815.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_122172_", "2022-09-30", "2022-01-01")["3.11"] == 140588
    # Hotéis Othon, 2022: três valores diferentes para os minoritários. O total fica vazio, e o EBIT, como publicado.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_124797_", "2022-12-31") == {"3.07": None, "3.09": None, "3.11": None, "3.11.02": None}
    # Economatica, 06/2025: a descontinuada foi somada duas vezes.
    assert certo(catalogo, "TOTAL_NOT_OWNERS_SUM_151186_", "2025-06-30", "2025-01-01") == {"3.10": None, "3.11": -10849}
    # São Carlos, 2016: a depreciação está entre os insumos, na 7.02.01.
    assert certo(catalogo, "DVA_DEPRECIATION_OMITTED_62998_", "2016-12-31")["7.04.01"] == -43701
    # Contax, 09/2024, individual: o fluxo de caixa, a mutação, o valor adicionado e o consolidado trazem 283.158, e a demonstração do resultado, 207.973.
    assert certo(catalogo, "INDIVIDUAL_PROFIT_CONTRADICTED_143278_", "2023-09-30") == {"3.07": None, "3.08": None, "3.09": None, "3.10": None, "3.11": 283158}
    # Metal Leve, 09/2018: com a individual provada, a mutação dá a divisão do consolidado.
    assert certo(catalogo, "SPLIT_AFTER_INDIVIDUAL_PROVEN_89630_", "2018-09-30") == {"3.11.01": 223811, "3.11.02": 1373}


def quadros(contas, nomes=None):
    return {k: {"analytic_value": str(v * 1_000_000), "account_name": (nomes or {}).get(k[2], "x")} for k, v in contas.items()}


LUCRO = {("True", "DRE", "3.04.05.01", ""): -20, ("True", "DRE", "3.11", ""): 80, ("False", "DRE", "3.11", ""): 80}
NOMES = {"3.04.05.01": "Participação de não controladores"}


@pytest.mark.parametrize("troca,nomes,parte", [
    ({}, NOMES, 20),  # o nome da conta e a individual
    ({}, None, "nada_diz_que_e_dos_minoritarios"),
    ({("True", "DMPL", "5.05.01", "Participação dos Não Controladores"): 35}, NOMES, None),  # outro quadro desmente
    ({("True", "DMPL", "5.05.01", "Participação dos Não Controladores"): 35, ("True", "DVA", "7.08.05.01", ""): 35}, NOMES, 35),  # os dois quadros concordam contra a conta
    ({("True", "DVA", "7.08.04", ""): 60, ("True", "DMPL", "5.05.01", "Patrimônio Líquido Consolidado"): 60}, NOMES, None),  # PDG 2009
])
def test_a_parte_dos_minoritarios(geradores, troca, nomes, parte):
    lida, motivo = geradores["minoritarios"].ler_janela(quadros(LUCRO | troca, nomes))
    assert motivo == parte if lida is None else lida["parte"] == (None if parte is None else parte * 1_000_000)


def test_total_que_so_um_quadro_desmente_fica(geradores):
    contas = {("False", "DRE", "3.11", ""): 80, ("True", "DMPL", "5.05.01", "Patrimônio Líquido"): 80, ("True", "DMPL", "5.05.01", "Patrimônio Líquido Consolidado"): 90,
              ("True", "DMPL", "5.05.01", "Participação dos Não Controladores"): 10, ("True", "DRE", "3.11", ""): 70}
    janela = {("1", "2020-01-01", "2020-12-31"): quadros(contas)}
    janela["1", "2020-01-01", "2020-12-31"]["True", "DRE", "3.11", ""]["company_id"] = "A"
    assert geradores["socios"].ler_todas(janela, {}) == {}


def prova(valor, conta="6.01.01.02", quadro="DFC_MI", documento="1", entregue="2020-03-01"):
    return {"documento": documento, "entregue": entregue, "quadro": quadro, "conta": conta, "nome": "Depreciação", "valor": valor}


def test_depreciacao_positiva_precisa_de_outra_linha_ja_entregue(geradores):
    corrigir = geradores["depreciacao"].corrigir_sinal
    linha = {"analytic_value": "500000", "filing_date": "2020-03-01"}
    assert corrigir(linha, [prova("300000"), prova("200000")])[:2] == ("correct", -500000)
    assert corrigir(linha, [prova("900000")])[0] == "restrict"
    assert corrigir(linha, [prova("500000", documento="2", entregue="2021-03-01")])[0] == "restrict"


def test_depreciacao_omitida(geradores):
    corrigir = geradores["depreciacao"].corrigir_omitida
    linha = {"analytic_value": "0", "filing_date": "2020-03-01", "document_id": "1"}
    janela = {"7.04.01": linha, "7.03": {"analytic_value": "9000000"}, "7.05": {"analytic_value": "9000000"}}
    assert corrigir(janela, [prova("500000")]) is None  # só o fluxo de caixa: fica o publicado
    assert corrigir(janela, [prova("500000"), prova("-500000", "7.02.01", "DVA")])[:2] == ("correct", -500000)
    assert corrigir(janela, [prova("500000"), prova("-500000", "7.04.01", "DVA", "2", "2021-03-01")])[::3] == ("correct", "2021-03-01")
    em_branco = janela | {"7.03": {"analytic_value": "0"}, "7.05": {"analytic_value": "0"}}
    assert corrigir(em_branco, [prova("500000")])[0] == "restrict"


def da_individual(**consolidado):
    contas = {("False", "DRE", "3.11", ""): 80, ("False", "DVA", "7.08.04", ""): 60, ("False", "DMPL", "5.05.01", "Patrimônio Líquido"): 60}
    partes = {("True", "DRE", {"total": "3.11", "dono": "3.11.01", "resto": "3.11.02"}[k], ""): v for k, v in consolidado.items()}
    return {k: r | {"canonical_id": str(k)} for k, r in quadros(contas | partes).items()}


@pytest.mark.parametrize("consolidado,saida", [
    ({"total": 65, "dono": 60, "resto": 5}, 60_000_000),  # o consolidado confirma os outros quadros
    ({"total": 60, "dono": 0, "resto": 0}, 60_000_000),  # as partes em branco, sem minoritários
    ({"total": 85, "dono": 80, "resto": 5}, None),  # o consolidado repete o publicado: pode ser reapresentação
    ({"total": 75, "dono": 70, "resto": 5}, None),  # ninguém confirma
])
def test_individual_desmentida_precisa_do_consolidado_ou_do_fluxo(geradores, consolidado, saida):
    assert geradores["individual"].ler(da_individual(**consolidado), {})[0] == saida


def test_o_consolidado_corrigido_pelo_catalogo_confirma_a_individual(geradores):
    janela = da_individual(total=80, dono=80, resto=0)
    corrigidas = {janela["True", "DRE", c, ""]["canonical_id"]: Decimal(60_000_000) for c in ("3.11", "3.11.01")}
    assert geradores["individual"].ler(janela, {})[0] is None
    assert geradores["individual"].ler(janela, corrigidas)[0] == 60_000_000


def test_janelas_vizinhas_das_corrigidas(geradores, catalogo):
    """A janela que publica só a parte dos controladores, ao lado de uma corrigida, também recebe a parte, com prova."""
    # Hotéis Othon, 1T15: a mutação está em branco, e o valor adicionado traz −532; o semestre menos o segundo trimestre dá o mesmo.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_47068_", "2015-03-31") == {"3.05": 6272, "3.07": 3349, "3.09": 1043, "3.11": 1043, "3.11.02": -532}
    # BHG, 1T12 no comparativo: o valor adicionado dela erra o sinal, e a prova é o documento que traz a mesma janela.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_26990_", "2012-03-31")["3.11"] == -2916
    # BHG, 1T14: a conta com o nome, o valor adicionado e a mutação trazem zero. Fica o publicado.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_37170_", "2014-03-31") == {}
    # Inepar, nove meses de 2018: o 79301 traz a mesma janela, com a conta de 3.914. O valor adicionado dos dois é o do semestre.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_90047_", "2018-09-30", "2018-01-01")["3.11"] == -107008
    # Lix, 3T13: nem o publicado (2.072) nem a individual (1.779) é o lucro total, que é −4.664 menos −6.343. O EBIT fica.
    assert certo(catalogo, "NCI_IN_OPERATING_RESULT_33098_", "2013-09-30", "2013-07-01") == {"3.07": 1679, "3.09": 1679, "3.11": 1679, "3.11.01": 1777, "3.11.02": -98}


def test_trimestre_e_acumulados_corrigidos_fecham(geradores):
    """Com os dois acumulados e o trimestre lidos nas vizinhas, a parte do trimestre é a diferença."""
    gerador = geradores["minoritarios"]
    lidas, _ = gerador.ler_todas(gerador.janelas())
    acrescentadas = {j: v for j, v in lidas.items() if "total_adicionado" in v}
    assert len(acrescentadas) == 20 and all(v["provas"] and v["parte"] is not None for v in acrescentadas.values())
    por_janela = {}
    for j, v in lidas.items():
        por_janela.setdefault((v["companhia"], *j[1:]), []).append(v)
    for ano in range(2015, 2020):
        semestre, primeiro, segundo = (por_janela["BR_CVM_006700", i, f][0]["parte"] for i, f in ((f"{ano}-01-01", f"{ano}-06-30"), (f"{ano}-01-01", f"{ano}-03-31"), (f"{ano}-04-01", f"{ano}-06-30")))
        assert abs(semestre - primeiro - segundo) <= gerador.FOLGA


def vizinha(**troca):
    contas = {("False", "DRE", "3.11", ""): 80, ("True", "DRE", "3.11", ""): 80, ("True", "DRE", "3.05", ""): 100, ("True", "DVA", "7.08.04", ""): 80, ("True", "DVA", "7.08.05.01", ""): 20}
    janela = quadros(contas | {tuple(k.split("|")): v for k, v in troca.pop("contas", {}).items()}, NOMES)
    janela["True", "DRE", "3.11", ""] |= {"company_id": "A", "filing_date": "2020-05-01"}
    return janela


def corrigida(parte=20, adicionado=20):
    m = 1_000_000
    return {"companhia": "A", "parte": Decimal(parte * m), "adicionado": Decimal(adicionado * m), "publicado": Decimal(300 * m), "data": "2020-08-01", "contas": ["3.04.05.01"], "linha": Decimal(parte * m),
            "dre": {"3.05": Decimal(400 * m)}}


@pytest.mark.parametrize("contas,semestre,saida", [
    ({}, corrigida(), (20_000_000, "2020-08-01")),  # o valor adicionado, desde que a vizinha mostrou o sinal
    ({}, corrigida(20, -20), (None, "2020-05-01")),  # na vizinha o sinal dele está trocado: sem prova, vazio
    ({"True|DMPL|5.05.01|Participação dos Não Controladores": 5}, corrigida(), (None, "2020-05-01")),  # a mutação não está em branco e desmente
    ({"True|DVA|7.08.05.01|": 0, "True|DMPL|5.05.01|Participação dos Não Controladores": 0, "True|DRE|3.04.05.01|": 0}, corrigida(), "a_parte_e_zero_ou_ate_2_mil"),
    ({"True|DRE|3.10|": 20, "True|DRE|3.11.02|": 20}, corrigida(), "x"),  # a parte está nas descontinuadas
])
def test_vizinha_precisa_de_prova(geradores, contas, semestre, saida):
    janela, outra = ("2", "2020-01-01", "2020-03-31"), ("1", "2020-01-01", "2020-06-30")
    lidas, fora = {outra: semestre}, {janela: "x"}
    geradores["minoritarios"].ler_vizinhas({janela: vizinha(contas=contas)}, lidas, fora, isoladas=False)
    assert (fora[janela] if janela in fora else (lidas[janela]["parte"], lidas[janela]["data"])) == saida


def test_vizinha_de_longe_fica_como_publicada(geradores):
    janela = ("2", "2020-01-01", "2020-03-31")
    lidas, fora = {("1", "2022-01-01", "2022-06-30"): corrigida()}, {janela: "x"}
    geradores["minoritarios"].ler_vizinhas({janela: vizinha()}, lidas, fora, isoladas=False)
    assert fora == {janela: "x"}


def test_depreciacao_dentro_de_um_custo_maior(geradores, catalogo):
    corrigir = geradores["depreciacao"].corrigir_pelo_ano
    m = 1_000_000
    semestre, nove = ("1", "True", "2012-01-01", "2012-06-30"), ("2", "True", "2012-01-01", "2012-09-30")
    linhas = {semestre: {"company_id": "A", "filing_date": "2012-08-01"}, nove: {"company_id": "A", "filing_date": "2012-11-01"}}
    doses = {semestre: (Decimal(13 * m), {"7.02.01": Decimal(132 * m)}), nove: (Decimal(20 * m), {"7.02.01": Decimal(139 * m)})}
    assert corrigir(semestre, doses, linhas)[::3] == ("restrict", "2012-08-01") and corrigir(nove, doses, linhas)[1] == -20 * m
    assert corrigir(semestre, doses | {nove: (Decimal(20 * m), {"7.02.01": Decimal(150 * m)})}, linhas) is None  # o resto do custo também mudou
    assert corrigir(semestre, doses | {nove: (Decimal(13 * m), {"7.02.01": Decimal(132 * m)})}, linhas) is None  # a depreciação não cresceu: não prova nada
    resto = {"insumos": "7.02.01", "documento": "9", "entregue": "2012-08-01", "consolidado": "True", "quadro": "DRE", "conta": "3.02.01", "nome": "Custo de Imóveis Vendidos", "ini": "", "fim": "",
             "valor": "-119000000"}
    pelo_resto = geradores["depreciacao"].corrigir_pelo_resto
    linha = linhas[semestre] | {"document_id": "1", "consolidated": "True"}
    assert pelo_resto(linha, doses[semestre], [resto])[1::2] == (-13 * m, "2012-08-01")
    assert pelo_resto(linha, doses[semestre], [resto | {"entregue": "2012-11-01"}]) is None
    assert pelo_resto(linha, doses[semestre], [resto | {"nome": "Materiais, Energia e Outros"}]) is None
    # São Carlos: o semestre de 2012 só tem prova na reapresentação, o 1T13 a tem no próprio documento, e o semestre de 2015 do consolidado não tem.
    assert certo(catalogo, "DVA_DEPRECIATION_OMITTED_20113_", "2012-06-30") == {"7.04.01": None}
    assert certo(catalogo, "DVA_DEPRECIATION_OMITTED_27249_cf6976d2", "2013-03-31") == {"7.04.01": -7107}
    assert certo(catalogo, "DVA_DEPRECIATION_OMITTED_22097_", "2012-09-30")["7.04.01"] is not None
    assert certo(catalogo, "DVA_DEPRECIATION_OMITTED_49523_", "2015-06-30") == {"7.04.01": None}
