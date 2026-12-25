"""As regras OWNERS_REPEAT_TOTAL_ de regras_curadas.json (versionado/audits/controladores_com_o_total_20261224)."""
import csv
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/controladores_com_o_total_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_controladores", PASTA / "gerar_regras.py")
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
    outras = {r["match"].get("canonical_id"): r for r in catalogo if not r["rule_id"].startswith(gerador.PREFIXO)}
    assert novas and gerador.regras(outras) == novas


def test_a_divisao_passa_pelos_controles_do_motor_e_o_total_nao_muda(catalogo, novas):
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    with (PASTA / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                       "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"],
                       "quality_status": "available"} for r in csv.DictReader(arquivo) if r["statement_type"] == "DRE" and r["analytic_value"]]
    ids = {r["canonical_id"] for r in linhas}
    contas = AccountingControls({"rules": [r for r in catalogo if r["match"].get("canonical_id") in ids]}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    tratadas = {r["canonical_id"]: r for r in contas.to_dicts()}
    for r in novas:
        linha = tratadas[r["match"]["canonical_id"]]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "restrict":
            assert linha["quality_status"] == "documentary_restriction"
        else:
            assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"]), r["source_location"]
    em_branco = {r["match"].get("canonical_id") for r in catalogo if r["rule_id"].startswith("BLANK_QUARTER_")}  # o 2T15 da Cobrasma (59161), que sai dos acumulados
    for r in linhas:
        if r["account_code"] == "3.11" and r["consolidated"] and r["canonical_id"] not in em_branco:
            assert tratadas[r["canonical_id"]]["quality_status"] == "available" and tratadas[r["canonical_id"]]["analytic_value"] == r["analytic_value"]


@pytest.mark.parametrize("individual,esperado", [(80, True), (90, False), (None, False)])
def test_a_individual_decide(gerador, individual, esperado):
    contas = {("True", "3.11"): 100, ("True", "3.11.01"): 100, ("True", "3.11.02"): 0, ("True", "7.08.04"): 100, ("True", "7.08.04.03"): 80, ("True", "7.08.04.04"): 20, ("False", "3.11"): individual}
    quadros = {k: {"analytic_value": "" if v is None else str(v * 1_000_000)} for k, v in contas.items()}
    assert gerador.ler_janela(quadros)[0]["provada"] is esperado


@pytest.mark.parametrize("troca,motivo", [
    ({("False", "3.11"): 100}, "a_individual_confirma_o_publicado"),
    ({("True", "3.11.01"): 80, ("True", "3.11.02"): 20}, "a_divisao_nao_repete_o_total"),
    ({("True", "7.08.04.04"): 0, ("True", "7.08.04.03"): 100}, "o_valor_adicionado_nao_separa_os_minoritarios"),
    ({("True", "7.08.04"): 120}, "o_valor_adicionado_nao_fecha"),
])
def test_sem_o_erro_nada_muda(gerador, troca, motivo):
    contas = {("True", "3.11"): 100, ("True", "3.11.01"): 100, ("True", "3.11.02"): 0, ("True", "7.08.04"): 100, ("True", "7.08.04.03"): 80, ("True", "7.08.04.04"): 20, ("False", "3.11"): 80} | troca
    assert gerador.ler_janela({k: {"analytic_value": str(v * 1_000_000)} for k, v in contas.items()}) == (None, motivo)


@pytest.mark.parametrize("individual,anterior,esperado", [
    (3879, 19524, (True, 2848)),  # Moura Dubeux 3T16: 23.403 - 19.524 = 3.879
    (3879, 15000, (False, 2848)),  # a diferença não confirma: fica vazio
    (3879, None, (False, 2848)),
    (6727, 19524, None),  # a individual é igual ao total: nada muda
])
def test_o_trimestre_isolado_segue_a_individual_quando_a_diferenca_a_confirma(gerador, individual, anterior, esperado):
    quadros = {k: {"analytic_value": str(v * 1000)} for k, v in {("True", "3.11"): 6727, ("True", "3.11.01"): 6727, ("True", "3.11.02"): 0, ("False", "3.11"): individual}.items()}
    lida, _ = gerador.ler_trimestre(quadros, {"dono": Decimal(23403000)}, None if anterior is None else Decimal(anterior * 1000))
    assert (lida and (lida["provada"], int(lida["parcela"] / 1000))) == esperado


def test_o_acumulado_anterior_vem_do_ultimo_documento_ja_entregue(gerador):
    def linha(documento, entregue, conta, valor):
        return {"company_id": "A", "document_id": documento, "filing_version": "1", "filing_date": entregue, "start_date": "2016-01-01", "end_date": "2016-06-30", "account_code": conta, "analytic_value": valor}
    linhas = [linha("1", "2016-08-10", "7.08.04", "100"), linha("1", "2016-08-10", "7.08.04.04", "20"), linha("2", "2016-10-01", "7.08.04", "100"), linha("2", "2016-10-01", "7.08.04.04", "30"),
              linha("3", "2017-08-10", "7.08.04", "100")]
    assert gerador.dono_anterior(linhas, "A", "2016-01-01", gerador.vespera("2016-07-01"), "2016-11-14") == (70, "2")
    assert gerador.dono_anterior(linhas, "A", "2016-01-01", "2016-06-30", "2016-01-01") == (None, None)
