"""Coluna da DRE com os números de outro período: o controle que a acusa (bloqueio B13)."""
import polars as pl

from marketdata.live.coluna_de_outro_periodo import ACCOUNTS, suspects

NINE, QUARTER, HALF = ("2024-01-01", "2024-09-30"), ("2024-07-01", "2024-09-30"), ("2024-01-01", "2024-06-30")
RIGHT, REPEATED, BEFORE = (3_852_378, 600_000, 550_000, 359_728), (1_349_106, 250_000, 240_000, 167_004), (2_503_272, 350_000, 310_000, 192_724)


def column(document, window, values, filed, company="BR_CVM_016616", order="ÚLTIMO", consolidated=False):
    return [{"company_id": company, "document_id": document, "filing_version": 1, "consolidated": consolidated, "currency": "REAL", "exercise_order": order,
             "start_date": window[0], "end_date": window[1], "statement_type": "DRE", "account_code": a, "analytic_value": v * 1000.0, "filing_date": filed}
            for a, v in zip(ACCOUNTS, values)]


def found(*columns):
    return suspects(pl.DataFrame([r for c in columns for r in c])).select("document_id", "start_date", "end_date", "causa", "desmentida_por").rows()


def test_acumulado_igual_ao_trimestre_e_desmentido_pela_soma_do_ano():
    rows = [column("1", HALF, BEFORE, "2024-08-10"), column("2", NINE, REPEATED, "2024-11-08"), column("2", QUARTER, REPEATED, "2024-11-08")]
    assert ("2", *NINE, "soma_do_ano", "1") in found(*rows)


def test_outro_documento_publica_a_janela_com_outros_numeros():
    rows = [column("2", NINE, REPEATED, "2024-11-08"), column("2", QUARTER, REPEATED, "2024-11-08"), column("3", NINE, RIGHT, "2025-11-10", order="PENÚLTIMO")]
    assert ("2", *NINE, "outro_documento", "3") in found(*rows)


def test_acumulado_de_companhia_que_comecou_no_trimestre_nao_e_desmentido():
    rows = [column("1", HALF, (0, 0, 0, 0), "2024-08-10"), column("2", NINE, REPEATED, "2024-11-08"), column("2", QUARTER, REPEATED, "2024-11-08")]
    assert {r[3] for r in found(*rows)} == {"sem_prova"}


def test_janela_confirmada_por_outro_documento_nao_aparece():
    rows = [column("2", NINE, REPEATED, "2024-11-08"), column("2", QUARTER, REPEATED, "2024-11-08"),
            column("3", NINE, REPEATED, "2025-11-10", order="PENÚLTIMO"), column("3", QUARTER, REPEATED, "2025-11-10", order="PENÚLTIMO")]
    assert found(*rows) == []


def test_escopo_que_comeca_agora_usa_o_acumulado_anterior_do_outro():
    rows = [column("1", HALF, BEFORE, "2024-08-10"), column("2", NINE, REPEATED, "2024-11-08", consolidated=True),
            column("2", QUARTER, REPEATED, "2024-11-08", consolidated=True)]
    assert ("2", *NINE, "soma_do_ano", "1") in found(*rows)


def test_trimestre_digitado_com_quatro_meses_e_companhia_diferente_nao_contam():
    typo = ("2024-06-01", "2024-09-30")
    assert found(column("2", QUARTER, REPEATED, "2024-11-08"), column("3", typo, REPEATED, "2025-11-10", order="PENÚLTIMO")) == []
    assert found(column("2", QUARTER, REPEATED, "2024-11-08"), column("3", NINE, REPEATED, "2024-11-08", company="BR_CVM_000001")) == []
