"""As regras OWNERS_CONFIRMED_BY_DOCUMENT_ e PROFIT_BLANK_QUARTER_ de regras_curadas.json (versionado/audits/divisao_do_lucro_complemento_20261225)."""
import importlib.util
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/divisao_do_lucro_complemento_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_complemento", PASTA / "gerar_regras.py")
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


def test_as_duas_partes_corrigidas_somam_o_total_e_o_total_nunca_muda_de_valor(gerador):
    partes = defaultdict(dict)
    for r in gerador.regras():
        partes[tuple(r["match"][k] for k in ("document_id", "start_date", "end_date"))][r["match"]["account_code"]] = r
    for janela in gerador.ler():
        p = partes[tuple(janela[k] for k in ("document_id", "start_date", "end_date"))]
        if gerador.motivo(janela) == gerador.ZERADO:
            assert set(p) == {"3.11", "3.11.01", "3.11.02"} and {r["action"] for r in p.values()} == {"restrict"}
            continue
        valor = {"3.11.01": janela["controladores"], "3.11.02": janela["minoritarios"]} | {k: Decimal(r["corrected_value"]) for k, r in p.items()}
        assert "3.11" not in p and sum(valor.values()) == janela["total"]


def test_a_janela_provada_em_outro_documento_aponta_uma_janela_corrigida_para_o_mesmo_valor(gerador, todas):
    """O outro documento tem uma regra que lhe dá o mesmo lucro dos controladores, e a data é a da entrega do mais recente dos dois."""
    corrigidas = {tuple(r["match"][k] for k in ("company_id", "document_id", "start_date", "end_date")): r for r in todas
                  if r["rule_id"].startswith("OWNERS_") and r["match"]["account_code"] == "3.11.01" and r.get("action") == "correct"}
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
    return r | {k: muda.get(k, "") for k in ("minoritarios_em_documento_vizinho", "acumulado_ja_corrigido", "outro_documento")}


ACUMULADO = {"acumulado_total": 300000, "acumulado_controladores": 270000, "acumulado_minoritarios": 30000, "acumulado_individual": 270000, "acumulado_dmpl_controladores": 270000,
             "acumulado_dmpl_minoritarios": 30000, "anterior_total": 200000, "anterior_dmpl_controladores": 180000}
ZERO = {"total": 0, "controladores": 0, "minoritarios": 0, "individual": 0}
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
    (ZERO | ACUMULADO, "trimestre todo zerado"),
    (ZERO | ACUMULADO | {"anterior_total": 300000}, ""),  # o acumulado não mudou: o zero pode ser verdadeiro
    (ZERO | ACUMULADO | {"anterior_total": None}, ""),
    (OUTRO, "a mesma janela provada em outro documento"),
    (OUTRO | {"outro_individual": 80000}, ""),
    (OUTRO | {"dmpl_controladores": 60000}, ""),  # a DMPL do próprio documento repete a DRE
])
def test_cada_criterio_pede_a_sua_prova(gerador, muda, motivo):
    assert gerador.motivo(caso(gerador, **muda)) == motivo
