"""As regras WRONG_PERIOD_ de regras_curadas.json (versionado/audits/colunas_de_outro_periodo_20261224)."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/colunas_de_outro_periodo_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_colunas", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def tratadas(gerador):
    """As linhas depois dos controles do motor, com a política da v17 e as regras: {canonical_id: linha}."""
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                   "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"]}
              for r in gerador.ler("linhas.csv") if r["analytic_value"]]
    contas = AccountingControls({"rules": gerador.regras()}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    return {r["canonical_id"]: r for r in contas.to_dicts()}


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador):
    gravadas = [r for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"] if r["rule_id"].startswith(gerador.PREFIXO)]
    assert gravadas == gerador.regras() and len(gravadas) > 0


def test_a_coluna_corrigida_passa_pelos_controles_do_motor(gerador, tratadas):
    vistas = 0
    for r in gerador.regras():
        linha, conta = tratadas[r["match"]["canonical_id"]], r["match"]["account_code"]
        assert linha["applied_rule_ids"] == [r["rule_id"]]
        if r["action"] == "correct" and conta in ("3.01", "3.05", "3.07", "3.11"):
            assert linha["quality_status"] == "available" and Decimal(str(linha["analytic_value"])) == Decimal(r["corrected_value"]), r["source_location"]
            vistas += 1
    assert vistas > 50


def test_a_ceg_recebe_os_nove_meses(gerador):
    ceg = {(r["match"]["start_date"], r["match"]["account_code"]): r for r in gerador.regras() if r["match"]["document_id"] == "142800"}
    assert ceg["2024-01-01", "3.01"]["corrected_value"] == "3852378000.00" and ceg["2024-01-01", "3.01"]["evidence_available_date"] == "2024-11-08"
    assert ceg["2023-07-01", "3.01"]["corrected_value"] == "1427499000.00"


def test_sem_a_prova_o_gerador_para(gerador):
    linhas, fontes = gerador.ler("linhas.csv"), gerador.ler("fontes.csv")
    ceg = next(c for c in gerador.ler("colunas.csv") if c["documento"] == "142800" and c["inicio"] == "2024-01-01")
    with pytest.raises(SystemExit, match="falta a parcela"):
        gerador.corrigir(ceg | {"parcelas": "+142800:2024-04-01:2024-06-30"}, linhas, fontes)
    with pytest.raises(SystemExit, match="não fecha"):
        gerador.corrigir(ceg, linhas, [r | {"valor": "0"} if r["conta"] == "3.09" else r for r in fontes])
    with pytest.raises(SystemExit, match="outros quadros"):
        gerador.corrigir(ceg | {"lucro_provado": "1"}, linhas, fontes)


def test_a_divisao_entre_os_socios_soma_o_lucro(gerador, tratadas):
    """Na Auren os minoritários levam a maior parte do lucro; no Café Solúvel o semestre não traz a divisão, e ela fica vazia."""
    mudadas = {(r["match"]["document_id"], r["match"]["start_date"], r["match"]["account_code"]): r.get("corrected_value") for r in gerador.regras() if r["match"]["account_code"].startswith("3.11")}
    assert [mudadas["110699", "2021-01-01", c] for c in ("3.11", "3.11.01", "3.11.02")] == ["101083000", "33101000", "67982000"]
    assert [mudadas["110699", "2020-01-01", c] for c in ("3.11", "3.11.01", "3.11.02")] == ["39564000.00", "10128000.00", "29436000.00"]
    assert mudadas["10985", "2010-04-01", "3.11.01"] is mudadas["10985", "2010-04-01", "3.11.02"] is None
    mexidas = {k[:2] for k in mudadas}
    colunas = {}
    for r in tratadas.values():
        if r["account_code"] in ("3.11", "3.11.01", "3.11.02") and r["quality_status"] == "available" and (r["document_id"], r["start_date"]) in mexidas:
            colunas.setdefault((r["document_id"], r["consolidated"], r["start_date"], r["end_date"]), {})[r["account_code"]] = Decimal(str(r["analytic_value"]))
    completas = {k: v for k, v in colunas.items() if len(v) == 3 and (v["3.11.01"] or v["3.11.02"])}
    fora = {k[0] for k, v in completas.items() if abs(v["3.11.01"] + v["3.11.02"] - v["3.11"]) > 5000}
    assert len(completas) > 10 and not fora
    assert mudadas["160188", "2025-04-01", "3.11"] == mudadas["160188", "2025-04-01", "3.11.01"] == "151089119"  # o ITR da própria Vivara traz R$ 1 milhão a mais no lucro total


def test_a_conta_que_o_documento_desmente_nao_volta_a_mostrar_o_publicado(gerador):
    entregue = {r["document_id"]: r["filing_date"] for r in gerador.ler("linhas.csv")}
    provadas = {(c["documento"], c["inicio"], c["fim"]) for c in gerador.ler("colunas.csv") if c["lucro_provado"]}
    contas = [r for r in gerador.regras() if (r["match"]["document_id"], r["match"]["start_date"], r["match"]["end_date"]) in provadas
              and r["match"]["account_code"] in ("3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01", "3.11.02")]
    assert {r["match"]["document_id"] for r in contas} >= {"60601", "110699", "160188"}
    assert all(r["evidence_available_date"] == entregue[r["match"]["document_id"]] for r in contas)


def test_as_colunas_trocadas_da_natura_e_a_subtracao_da_nexpe(gerador):
    """Individuais lidas em 26/12/2026: na Natura, o 2T10 e o semestre de 2011 estavam um no lugar do outro; na Nexpe, vale o acumulado menos o anterior."""
    certo = {(r["match"]["document_id"], r["match"]["start_date"], r["match"]["account_code"]): int(Decimal(r["corrected_value"])) for r in gerador.regras()
             if r["action"] == "correct" and not r["match"]["consolidated"]}
    assert [certo["10220", i, c] for i in ("2010-04-01", "2011-01-01") for c in ("3.01", "3.11")] == [1369167000, 191496000, 2680224000, 338611000]
    assert {certo[d, "2023-04-01", "3.11"] for d in ("130043", "131995", "132695", "140638", "140647", "141269")} == {-22547000}
    assert {certo[d, "2023-07-01", "3.11"] for d in ("132123", "142761")} == {-13834000}


def test_os_nove_meses_da_ybyra_ficam_vazios(gerador):
    nove = [r for r in gerador.regras() if (r["match"]["document_id"], r["match"]["consolidated"]) == ("153389", False)]
    assert nove and all(r["action"] == "restrict" and r["match"]["start_date"] == "2025-01-01" for r in nove)
