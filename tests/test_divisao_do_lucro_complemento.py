"""As regras OWNERS_CONFIRMED_BY_DOCUMENT_ e BLANK_QUARTER_ de regras_curadas.json (versionado/audits/divisao_do_lucro_complemento_20261225)."""
import importlib.util
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/divisao_do_lucro_complemento_20261225"


def carregar(nome):
    spec = importlib.util.spec_from_file_location(f"complemento_{nome}", PASTA / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def gerador():
    return carregar("gerar_regras")


@pytest.fixture(scope="module")
def em_branco():
    return carregar("gerar_trimestres_em_branco")


@pytest.fixture(scope="module")
def todas(gerador):
    return json.loads(gerador.REGRAS.read_text("utf8"))["rules"]


def test_as_regras_gravadas_sao_as_que_saem_das_janelas_e_nenhuma_linha_tem_duas(gerador, todas):
    gravadas = [r for r in todas if r["rule_id"].startswith(gerador.PREFIXO)]
    outras = {r["match"].get("canonical_id") for r in todas if not r["rule_id"].startswith(gerador.PREFIXO)}
    assert gravadas == gerador.regras(outras) and gravadas
    vezes = Counter(r["match"].get("canonical_id") for r in todas)
    assert {vezes[r["match"]["canonical_id"]] for r in gravadas} == {1}


def test_as_duas_partes_corrigidas_somam_o_total_e_o_total_nunca_muda_de_valor(gerador):
    partes = defaultdict(dict)
    for r in gerador.regras():
        partes[tuple(r["match"][k] for k in ("document_id", "start_date", "end_date"))][r["match"]["account_code"]] = r
    for janela in gerador.ler():
        p = partes[tuple(janela[k] for k in ("document_id", "start_date", "end_date"))]
        valor = {"3.11.01": janela["controladores"], "3.11.02": janela["minoritarios"]} | {k: Decimal(r["corrected_value"]) for k, r in p.items()}
        assert "3.11" not in p and sum(valor.values()) == janela["total"]


def test_a_janela_provada_em_outro_documento_aponta_uma_janela_corrigida_para_o_mesmo_valor(gerador, todas):
    """O outro documento tem uma regra que lhe dá o mesmo lucro dos controladores, e a data é a da entrega do mais recente dos dois."""
    corrigidas = {tuple(r["match"][k] for k in ("company_id", "document_id", "start_date", "end_date")): r for r in todas
                  if r["rule_id"].startswith(("OWNERS_", "WINDOW_READ_20261225_", "NCI_IN_OPERATING_RESULT_", "NCI_IN_DISCONTINUED_", "TOTAL_NOT_OWNERS_SUM_")) and r["match"]["account_code"] == "3.11.01" and r.get("action") == "correct"}
    daqui = {r["match"]["canonical_id"]: r for r in todas if r["rule_id"].startswith(gerador.PREFIXO)}
    repetidas = [r for m, r in gerador.classificar(gerador.ler()) if m == gerador.REPETIDA]
    assert repetidas
    for r in repetidas:
        outra = corrigidas.get((r["company_id"], r["outro_documento"], r["start_date"], r["end_date"]))
        certo = Decimal(outra["corrected_value"]) if outra else r["outro_controladores"]
        assert abs(certo - r["individual"]) <= gerador.FOLGA, r["document_id"]
        for linha in (r["id_controladores"], r["id_minoritarios"]):
            if linha in daqui:
                assert daqui[linha]["evidence_available_date"] == max(r["filing_date"], r["outra_entrega"])


def caso(gerador, **muda):
    base = dict.fromkeys(gerador.VALORES) | {"total": 100000, "controladores": 60000, "minoritarios": 10000, "individual": 90000, "balanco_minoritarios_max": 50000} | muda
    r = {k: None if v is None else Decimal(v) for k, v in base.items() if k in gerador.VALORES}
    return r | {k: muda.get(k, "") for k in ("minoritarios_em_documento_vizinho", "acumulado_ja_corrigido", "outro_documento", "dmpl_repete_a_dre_em_outro_documento")}


ACUMULADO = {"acumulado_total": 300000, "acumulado_controladores": 270000, "acumulado_minoritarios": 30000, "acumulado_individual": 270000, "acumulado_dmpl_controladores": 270000,
             "acumulado_dmpl_minoritarios": 30000, "anterior_total": 200000, "anterior_dmpl_controladores": 180000}
OUTRO = {"minoritarios": 40000, "outro_documento": "1", "outro_total": 100000, "outro_controladores": 60000, "outro_minoritarios": 40000, "outro_individual": 90000}


@pytest.mark.parametrize("muda, motivo", [
    ({}, "a outra linha da DRE"),
    ({"minoritarios": 12000}, ""),  # o resto do lucro não é igual a nada
    ({"individual": None}, ""),
    ({"controladores": 90000, "minoritarios": 10000}, ""),  # a DRE já está certa
    ({"controladores": 10000, "minoritarios": 90000}, "linhas trocadas"),
    ({"minoritarios": 40000, "dmpl_minoritarios": 10000}, "os minoritários da DMPL"),
    ({"minoritarios": 40000, "balanco_inicio": 40000, "balanco_fim": 50000}, "a variação dos minoritários no balanço"),
    ({"minoritarios": 40000, "balanco_inicio": 40000, "balanco_fim": 53000}, ""),
    ({"minoritarios": 40000, "dmpl_controladores": 90000, "dmpl_minoritarios": 10000}, "mutação do patrimônio"),
    ({"individual": 100000, "minoritarios": 40000, "balanco_minoritarios_max": 0}, "lucro partido sem minoritários"),
    ({"individual": 100000, "minoritarios": 40000}, ""),  # há minoritários no balanço
    ({"individual": 100000, "minoritarios": 40000, "balanco_minoritarios_max": 0, "minoritarios_em_documento_vizinho": "sim"}, ""),
    ({"minoritarios": 40000} | ACUMULADO, "trimestre por diferença"),
    ({"minoritarios": 40000} | ACUMULADO | {"anterior_dmpl_controladores": 150000}, ""),
    (OUTRO, "a mesma janela provada em outro documento"),
    (OUTRO | {"outro_individual": 80000}, ""),
    (OUTRO | {"dmpl_controladores": 60000}, ""),  # a DMPL do próprio documento repete a DRE
    ({"dmpl_controladores": 60000}, ""),
    ({"dmpl_repete_a_dre_em_outro_documento": "sim"}, ""),
])
def test_cada_criterio_pede_a_sua_prova(gerador, muda, motivo):
    assert gerador.motivo(caso(gerador, **muda)) == motivo


def test_o_trimestre_em_branco_sai_da_dre_inteira_e_as_regras_gravadas_sao_as_da_lista(em_branco, todas):
    gravadas = [r for r in todas if r["rule_id"].startswith(em_branco.PREFIXO)]
    outras = {r["match"].get("canonical_id") for r in todas if not r["rule_id"].startswith(em_branco.PREFIXO)}
    assert gravadas == em_branco.regras(outras) and gravadas
    vazias = {(r["document_id"], r["account_code"]) for r in em_branco.ler() if r["acumulado_de_outro_periodo"] == "sim"}
    assert {(r["match"]["document_id"], r["match"]["account_code"]) for r in gravadas if r["action"] == "restrict"} == vazias
    assert {d for d, _ in vazias} == {"50061", "51805", "59161", "60601", "60908"} and ("60601", "3.11") not in vazias
    assert {r["action"] for r in gravadas} == {"mark_not_reported_window", "restrict"} and {r["match"]["consolidated"] for r in gravadas} == {True, False}
    vezes = Counter(r["match"].get("canonical_id") for r in todas)
    assert {vezes[r["match"]["canonical_id"]] for r in gravadas} == {1}
    contas = defaultdict(set)
    for r in todas:
        contas[tuple(r["match"][k] for k in ("document_id", "consolidated", "end_date"))].add(r["match"]["account_code"])
    janelas = {tuple(r["match"][k] for k in ("document_id", "consolidated", "end_date")) for r in gravadas}
    # em dois trimestres da 011207, o catálogo da v17 já tem a regra do lucro
    assert len(janelas) == 108 and sum({"3.01", "3.05", "3.11"} <= contas[j] for j in janelas) >= 106


@pytest.mark.parametrize("muda, certo", [({}, True), ({"valor": "5"}, False), ({"maior_valor_da_dre": "7000"}, False), ({"acumulado": "100000"}, False), ({"acumulado": "0"}, False)])
def test_o_zero_so_cai_quando_o_acumulado_o_desmente(em_branco, muda, certo):
    assert em_branco.desmentido({"valor": "0", "maior_valor_da_dre": "0", "acumulado": "-250000", "anterior": "100000"} | muda) is certo


def test_a_linha_que_depende_do_acumulado_corrigido_tem_a_correcao_no_catalogo(em_branco, todas):
    dependem = [r for r in em_branco.ler() if r["acumulado_corrigido_em"]]
    assert len(dependem) == 53 and not any(r["acumulado_de_outro_periodo"] for r in dependem)
    assert em_branco.sem_acumulado_corrigido(todas) == []
    assert len({x[:3] for x in em_branco.sem_acumulado_corrigido([])}) == 53


@pytest.fixture(scope="module")
def outro():
    return carregar("gerar_outro_documento")


def test_a_divisao_de_outro_documento_vem_da_lista_e_vale_desde_a_prova(outro, todas):
    ocupadas = {r["match"].get("canonical_id") for r in todas if not r["rule_id"].startswith(outro.PREFIXO)}
    novas = outro.regras(ocupadas)
    assert [r for r in todas if r["rule_id"].startswith(outro.PREFIXO)] == novas
    linhas = {r["id_controladores"]: r for r in outro.ler()}
    for regra in (r for r in novas if r["match"]["account_code"] == "3.11.01"):
        r = linhas[regra["match"]["canonical_id"]]
        assert Decimal(regra["corrected_value"]) == r["individual"]
        assert regra["evidence_available_date"] == max(r["filing_date"], r["prova_entrega"])


JANELA = {"escala_do_catalogo": "", "modo": "janela", "total": 100000, "controladores": 40000, "minoritarios": 60000, "individual": 90000, "prova_total": 100000, "prova_controladores": 90000,
          "prova_minoritarios": 10000, "prova_individual": 90000}


@pytest.mark.parametrize("muda, vale", [
    ({}, True),
    ({"prova_total": 120000, "prova_minoritarios": 30000}, False),
    ({"prova_controladores": 40000, "prova_minoritarios": 60000}, False),
    ({"dmpl_controladores": 40000, "dmpl_minoritarios": 60000}, False),
    ({"controladores": 0, "minoritarios": 0}, True),  # partes em branco
    ({"controladores": 0, "minoritarios": 0, "balanco_fim": 0}, False),  # sem minoritários no balanço, o motor já resolve
    ({"controladores": 0, "minoritarios": 0, "prova_total": 120000, "prova_minoritarios": 30000}, False),
    ({"modo": "diferenca", "prova_total": 150000, "prova_controladores": 130000, "prova_minoritarios": 20000, "prova_individual": 130000,
      "trimestre_total": 50000, "trimestre_controladores": 40000, "trimestre_minoritarios": 10000, "trimestre_individual": 40000}, True),
    ({"modo": "acumulado", "prova_total": 150000, "prova_controladores": 130000, "prova_minoritarios": 20000, "prova_individual": 130000,
      "trimestre_total": 50000, "trimestre_controladores": 45000, "trimestre_minoritarios": 5000, "trimestre_individual": 40000}, False),  # o acumulado anterior tem a divisão errada
])
def test_a_prova_pede_o_mesmo_total_o_mesmo_individual_e_a_divisao_certa(outro, muda, vale):
    r = dict.fromkeys(outro.VALORES, "") | {k: v if isinstance(v, str) else str(v) for k, v in (JANELA | muda).items()}
    assert outro.provada(outro.converter([r])[0]) is vale


@pytest.mark.parametrize("muda, valor", [
    ({}, 10000),
    ({"individual": 100000}, 0),
    ({"individual": 100000, "balanco_minoritarios_max": 5000}, None),
    ({"dmpl_controladores": 90000, "dmpl_minoritarios": 30000}, None),
])
def test_os_minoritarios_ficam_vazios_quando_o_documento_desmente_o_resto(outro, muda, valor):
    r = dict.fromkeys(outro.VALORES, "") | {k: v if isinstance(v, str) else str(v) for k, v in (JANELA | muda).items()}
    assert outro.minoritarios(outro.converter([r])[0]) == valor
