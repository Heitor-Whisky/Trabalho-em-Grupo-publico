"""As regras OWNERS_FROM_EQUITY_STATEMENT_ e OWNERS_SPLIT_CONTRADICTED_ de regras_curadas.json (versionado/audits/divisao_do_lucro_20261225)."""
import importlib.util
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/divisao_do_lucro_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_divisao", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def todas(gerador):
    return json.loads(gerador.REGRAS.read_text("utf8"))["rules"]


def test_as_regras_gravadas_sao_as_que_saem_das_janelas_e_nenhuma_linha_tem_duas(gerador, todas):
    gravadas = [r for r in todas if r["rule_id"].startswith(gerador.PREFIXOS)]
    outras = {r["match"].get("canonical_id") for r in todas if not r["rule_id"].startswith(gerador.PREFIXOS)}
    assert gravadas == gerador.regras(outras) and gravadas
    vezes = Counter(r["match"].get("canonical_id") for r in todas)
    assert {vezes[r["match"]["canonical_id"]] for r in gravadas} == {1}


def test_toda_janela_provada_tem_as_duas_partes_certas_com_a_regra_desta_pasta_ou_com_a_de_outra(gerador, todas):
    """A janela que outra regra curada já grava tem de ficar com o mesmo valor; a que uma regra deixava vazia e a DMPL prova não pode sobrar."""
    regra = {r["match"].get("canonical_id"): r for r in todas}
    totais = {tuple(r["match"].get(k) for k in ("document_id", "start_date", "end_date")): Decimal(r["corrected_value"]) for r in todas
              if r["match"]["statement_type"] == "DRE" and r["match"]["account_code"] == "3.11" and r["match"].get("consolidated") and r["action"] == "correct"}
    for motivo, r, deles in gerador.classificar(gerador.ler()):
        if motivo not in gerador.PROVADAS:
            continue
        total = totais.get((r["document_id"], r["start_date"], r["end_date"]), r["total"])  # a parte dos minoritários sai do total corrigido, quando outra regra o corrige
        for linha, publicado, certo in ((r["id_controladores"], r["controladores"], deles), (r["id_minoritarios"], r["minoritarios"], total - deles)):
            gravado = Decimal(regra[linha]["corrected_value"]) if linha in regra else publicado
            assert abs(gravado - certo) <= gerador.FOLGA, (r["document_id"], r["start_date"], r["end_date"])


def test_as_duas_partes_corrigidas_somam_o_total(gerador):
    partes = defaultdict(dict)
    for r in gerador.regras():
        partes[tuple(r["match"][k] for k in ("document_id", "start_date", "end_date"))][r["match"]["account_code"]] = r
    for janela in gerador.ler():
        p = partes.get((janela["document_id"], janela["start_date"], janela["end_date"]), {})
        if p and all(r["action"] == "correct" for r in p.values()):
            valor = {"3.11.01": janela["controladores"], "3.11.02": janela["minoritarios"]} | {k: Decimal(r["corrected_value"]) for k, r in p.items()}
            assert sum(valor.values()) == janela["total"]


def caso(**muda):
    base = {"total": 100000, "controladores": 40000, "minoritarios": 60000, "individual": 90000, "dmpl_controladores": 90000, "dmpl_minoritarios": 10000, "dmpl_minoritarios_max": 50000,
            "balanco_minoritarios_max": 50000, "dmpl_acumulado_anterior": None, "total_acumulado_anterior": 0, "variacao_dos_minoritarios": 10000} | muda
    return {k: None if v is None else Decimal(v) for k, v in base.items()}


@pytest.mark.parametrize("muda, motivo", [
    ({}, "mutação do patrimônio"),
    ({"dmpl_minoritarios": 5000}, "a DMPL não soma o total"),
    ({"individual": 87000}, "o lucro individual não confirma"),
    ({"individual": None}, "o lucro individual não confirma"),
    ({"dmpl_controladores": 100000, "individual": 100000, "dmpl_minoritarios": None}, "há minoritários no patrimônio e nenhum no lucro da DMPL"),
    ({"dmpl_controladores": 100000, "individual": 100000, "dmpl_minoritarios": None, "dmpl_minoritarios_max": 0, "balanco_minoritarios_max": 0}, "mutação do patrimônio"),
    ({"controladores": 90000, "minoritarios": 10000}, "a DRE já está certa"),
    ({"variacao_dos_minoritarios": 1000}, "a parte dos minoritários na DMPL não aparece no patrimônio deles"),
    ({"variacao_dos_minoritarios": 1000, "controladores": 10000, "minoritarios": 90000}, "mutação do patrimônio"),  # as linhas trocadas: a DRE traz o mesmo valor
    ({"controladores": 104000, "minoritarios": -4000, "individual": 100000, "dmpl_controladores": 100000, "dmpl_minoritarios": 4000},
     "a soma falha pelos minoritários, e a parte dos controladores difere por arredondamento"),
    ({"controladores": 0, "minoritarios": 100000, "individual": 100000, "dmpl_controladores": 100000, "dmpl_minoritarios": 3000}, "mutação do patrimônio"),
])
def test_o_acumulado_so_e_corrigido_com_as_duas_provas(gerador, muda, motivo):
    assert gerador.motivo_do_acumulado(caso(**muda)) == motivo


@pytest.mark.parametrize("muda, motivo", [
    ({"controladores": 10000, "minoritarios": 90000}, "trimestre"),  # as linhas trocadas
    ({"individual": 100000}, "trimestre"),  # não sobra nada aos minoritários
    ({"dmpl_acumulado_anterior": 0}, "trimestre por diferença"),
    ({}, "trimestre desmentido"),
    ({"individual": None}, "sem lucro individual"),
    ({"individual": 100000, "total_acumulado_anterior": -9000}, "o total do trimestre não fecha com os acumulados"),
    ({"individual": 100000, "total_acumulado_anterior": None}, "não há acumulado anterior para conferir o total do trimestre"),
    ({"controladores": 0, "minoritarios": 0}, "as duas linhas do trimestre zeradas"),
])
def test_o_trimestre_isolado_so_e_corrigido_quando_o_resto_se_prova(gerador, muda, motivo):
    assert gerador.motivo_do_trimestre(caso(dmpl_controladores=None, dmpl_minoritarios=None) | {k: None if v is None else Decimal(v) for k, v in muda.items()}, caso()) == motivo
    assert gerador.motivo_do_trimestre(caso(), None) == "o acumulado do documento não foi corrigido"
