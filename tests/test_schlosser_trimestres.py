"""Os trimestres da Schlosser em datas_de_prova.json (versionado/audits/schlosser_trimestres_20261225)."""
import importlib.util
import json
from pathlib import Path

import pytest

from marketdata.live.vintage import with_evidence_dates

PASTA = Path(__file__).resolve().parents[1] / "versionado/audits/schlosser_trimestres_20261225"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_valores_schlosser", PASTA / "gerar_valores.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def corrigidas(gerador):
    """As regras de escala dos documentos depois das entradas do arquivo: {(documento, início, fim, conta): valor em R$ mil}."""
    linhas = [r for r in gerador.ler("linhas.csv") if r["canonical_id"]]
    regras = [{"rule_id": f"V12-SCALE-{r['documento']}-{r['canonical_id'][:20]}", "match": {"document_id": r["documento"], "filing_version": 1, "canonical_id": r["canonical_id"]},
               "action": "correct", "factor": "1000", "evidence_available_date": r["entregue"], "reason": "", "source_location": ""} for r in linhas]
    entradas = [e for e in json.loads(gerador.ARQUIVO.read_text("utf8"))["documentos"] if e["reason"] == gerador.MOTIVO]
    novas = {r["match"]["canonical_id"]: r for r in with_evidence_dates(regras, entradas)}
    return {(r["documento"], r["inicio"], r["fim"], r["conta"]): int(novas[r["canonical_id"]].get("corrected_value", int(r["valor_mil"]) * 1000)) // 1000 for r in linhas}


def test_as_entradas_gravadas_sao_as_que_saem_das_linhas(gerador):
    registro = json.loads(gerador.ARQUIVO.read_text("utf8"))
    assert gerador.documentos(registro["documentos"]) == registro["documentos"]
    ids = [c for e in registro["documentos"] for c in e.get("valores", {})]
    assert len(ids) == len(set(ids)), "uma linha em duas entradas"


@pytest.mark.parametrize("documento, inicio, fim, lucro", [
    ("98645", "2019-07-01", "2019-09-30", -1857), ("104648", "2020-01-01", "2020-03-31", -65), ("141233", "2024-04-01", "2024-06-30", -163), ("150900", "2024-04-01", "2024-06-30", -163),
    ("143037", "2024-01-01", "2024-09-30", 21635), ("143037", "2024-07-01", "2024-09-30", -8280), ("152848", "2024-07-01", "2024-09-30", -8280), ("152848", "2025-01-01", "2025-09-30", -228)])
def test_o_lucro_certo(corrigidas, documento, inicio, fim, lucro):
    assert corrigidas[documento, inicio, fim, "3.11"] == lucro


def test_o_acumulado_e_a_soma_dos_trimestres(gerador, corrigidas):
    """Depois da correção, o acumulado do documento menos o trimestre é o acumulado anterior, com R$ 2 mil de arredondamento."""
    todas, _ = gerador.colunas()
    for caso in gerador.ler("janelas.csv"):
        ano = f"{caso['fim'][:4]}-01-01"
        antes = f"{caso['fim'][:4]}-{'03-31' if caso['fim'][5:7] == '06' else '06-30'}"
        for conta in ("3.01", "3.05", "3.07", "3.11"):
            velho = corrigidas.get((caso["documento_anterior"], ano, antes, conta), int(todas[caso["documento_anterior"], ano, antes][conta]["valor_mil"]))
            assert abs(corrigidas[caso["documento"], ano, caso["fim"], conta] - corrigidas[caso["documento"], caso["inicio"], caso["fim"], conta] - velho) <= 2, (caso, conta)
