"""As regras das janelas que a busca de erros de conta propôs fora do catálogo (25/12/2026)."""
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
