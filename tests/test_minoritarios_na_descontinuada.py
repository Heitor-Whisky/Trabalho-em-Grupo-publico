"""As regras NCI_IN_DISCONTINUED_ de regras_curadas.json (versionado/audits/minoritarios_na_descontinuada_20261224)."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/minoritarios_na_descontinuada_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_minoritarios", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def catalogo(gerador):
    return json.loads(gerador.REGRAS.read_text("utf8"))["rules"]


@pytest.fixture(scope="module")
def novas(catalogo, gerador):
    return [r for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)]


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador, catalogo, novas):
    outras = {r["match"]["canonical_id"] for r in catalogo if not r["rule_id"].startswith(gerador.PREFIXO)}
    assert novas and gerador.regras(outras)[0] == novas


def test_o_valor_provado_passa_pelos_controles_do_motor(catalogo, novas):
    """Com todas as regras curadas do documento, o lucro certo e as duas partes saem disponíveis, e a conta sem prova sai vazia."""
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                       "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"],
                       "quality_status": "available"} for r in csv.DictReader(arquivo) if r["statement_type"] == "DRE" and r["analytic_value"]]
    ids = {r["canonical_id"] for r in linhas}
    do_documento = [r for r in catalogo if r["match"].get("canonical_id") in ids]
    contas = AccountingControls({"rules": do_documento}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    tratadas = {r["canonical_id"]: r for r in contas.to_dicts()}
    for r in novas:
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "restrict":
            assert linha["quality_status"] == "documentary_restriction"
        else:
            assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"]), r["source_location"]


def test_o_total_corrigido_e_a_soma_das_duas_partes(catalogo):
    """Nas janelas corrigidas, o lucro da Helbor de 2013 volta a R$ 460.277 mil, com R$ 304.121 mil dos controladores."""
    helbor = {r["match"]["account_code"]: int(r["corrected_value"]) for r in catalogo
              if r["rule_id"].startswith("NCI_IN_DISCONTINUED_35297_") and r["match"]["end_date"] == "2013-12-31"}
    assert helbor == {"3.10": 0, "3.11": 460277000, "3.11.02": 156156000}


@pytest.mark.parametrize("troca,motivo", [
    ({"nome": "Resultado da operação vendida"}, "nada_diz_que_e_dos_minoritarios"),
    ({"3.11": 90}, "a_soma_nao_fecha"),
    ({"3.10": 0}, "sem_valor_na_descontinuada"),
    ({"3.11.01": 90, "3.11.02": -10, "individual": 90}, "o_publicado_ja_soma_as_duas_partes"),  # Alpargatas 2020: a conta fala dos minoritários da operação vendida
    ({"nome": "Resultado da operação vendida", "3.11.01": 100, "3.11.02": -20, "individual": 70}, "nada_diz_que_e_dos_minoritarios"),  # Marfrig 06/2012
])
def test_operacao_descontinuada_de_verdade_nao_muda(gerador, troca, motivo):
    contas = {"3.09": 100, "3.10": -20, "3.10.01": -20, "3.11": 80, "3.11.01": 80, "3.11.02": 0} | {k: v for k, v in troca.items() if k not in ("nome", "individual")}
    quadros = {("True", "DRE", c, ""): {"analytic_value": str(v * 1_000_000), "account_name": troca.get("nome", "Participação de não controladores") if c == "3.10.01" else c}
               for c, v in contas.items()}
    quadros["False", "DRE", "3.11", ""] = {"analytic_value": str(troca.get("individual", 80) * 1_000_000), "account_name": "Lucro"}
    assert gerador.ler_janela(quadros) == (None, motivo)


def test_individual_que_desmente_a_parte_dos_controladores_deixa_vazio(gerador):
    """Equatorial 2009, na DFP 2010 v1: o valor adicionado diz de quem é a parcela, mas a individual traz outro lucro."""
    valores = {"3.09": 100, "3.10": -20, "3.11": 80, "3.11.01": 0, "3.11.02": 80}
    quadros = {("True", "DRE", c, ""): {"analytic_value": str(v * 1_000_000), "account_name": c} for c, v in valores.items()}
    quadros["True", "DVA", "7.08.04.04", ""] = {"analytic_value": "20000000", "account_name": "Participação dos não controladores"}
    quadros["False", "DRE", "3.11", ""] = {"analytic_value": "75000000", "account_name": "Lucro"}
    lida, _ = gerador.ler_janela(quadros)
    assert lida["confirma"] == [] and not lida["controladores"]
