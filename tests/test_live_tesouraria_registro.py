"""Gerador do registro da tesouraria (fase E, E5; revisão do PR 110, M1): trava da posição superada e cálculo da linha (fórmula da T2)."""
import json
from pathlib import Path

import pytest

from marketdata.live import tesouraria_prova as tp
from marketdata.live import tesouraria_registro as tr

ROOT = Path(__file__).resolve().parents[1]
RULE = tp.validate(json.loads((ROOT / tp.RULE).read_text("utf8")))

# Oi 011312, FRE 82968: 148.282.004 ON de 31/12/2017; o FRE RAD 84733 (posição de 31/12/2018, entregue em 31/05/2019) dá 32.030.599
OI = {"veredito": "certa", "tipo": "FRE", "tes_ref": "2017-12-31", "dt_refer": "2018-01-01", "tesouraria": 148_282_004.0}
OI_POS = [{"documento": "FRE RAD 84733", "data": "2018-12-31", "entregue": "2019-05-31", "quantidade": 32_030_599.0},
          {"documento": "FRE RAD 72000", "data": "2016-12-31", "entregue": "2017-05-31", "quantidade": 1.0}]


def test_the_rule_has_its_own_limit_for_the_superseded_position():
    assert RULE["limite_posicao_superada"] == 0.005
    with pytest.raises(ValueError):
        tp.validate(RULE | {"limite_posicao_superada": 0.2})


def test_a_later_position_delivered_before_the_line_supersedes_the_document():
    g = tr.posicao_superada(OI_POS, "2017-12-31", 148_282_004.0, "2019-06-28", RULE)
    assert g["documento"] == "FRE RAD 84733"
    assert tr.posicao_superada(OI_POS, "2017-12-31", 148_282_004.0, "2019-05-30", RULE) is None  # not yet delivered on the line's date
    assert tr.posicao_superada(OI_POS, "2017-12-31", 32_100_000.0, "2019-06-28", RULE) is None  # within 0.5%: same position


def test_a_certain_document_with_a_superseded_month_goes_to_reading():
    out = tr.documento({"ON": OI}, [("2019-05", "ON", "2019-05-30"), ("2019-06", "ON", "2019-06-28")], lambda k: OI_POS, RULE)
    assert out["proposta"] == "leitura" and out["causa"] == "posicao_superada_possivel"
    assert [m for m, _, g in out["travas"] if g] == ["2019-06"]  # the whole document goes, the clean month included
    assert tr.documento({"ON": OI}, [("2019-05", "ON", "2019-05-30")], lambda k: OI_POS, RULE)["proposta"] == "conferida"


def test_without_proof_or_with_another_cause_the_document_is_read():
    out = tr.documento({"ON": OI | {"veredito": "sem_prova", "causa": "sem_evidencia"}}, [], lambda k: [], RULE)
    assert out["proposta"] == "leitura" and "sem_prova" in out["causa"]
    assert tr.documento({"ON": OI | {"veredito": "escala_trocada"}}, [], lambda k: [], RULE)["proposta"] == "linhas"


# Grendene 019615, ITR 88803: 370 milhões de ON em tesouraria lidas no lugar de 370 mil
G = {"veredito": "escala_trocada", "tipo": "ITR", "dt_refer": "2019-09-30", "tesouraria": 370_000_000.0}
LIN = {"a": "2019-10-31", "me_documental": 10.0 * 532_160_000, "q_ON": 532_160_000.0, "emitidas_ON": 902_160_000.0, "tes_ON": 370_000_000.0,
       "me_ON": 10.0 * 532_160_000}


def test_the_line_takes_the_price_of_the_table_and_the_formula_of_t2():
    out = tr.linha(LIN, {"ON": G}, lambda k: [], RULE)
    assert out["ok"] and out["delta"] == pytest.approx(10.0 * (370_000_000 - 370_000))


def test_a_line_that_does_not_reconcile_or_hides_another_class_is_not_proposed():
    assert not tr.linha(LIN | {"q_ON": 1.0}, {"ON": G}, lambda k: [], RULE)["ok"]
    out = tr.linha(LIN, {"ON": G, "PN": G | {"veredito": "sem_prova"}}, lambda k: [], RULE)
    assert not out["ok"] and "outra classe pendente" in out["fora"][0]
    pos = [{"documento": "FRE RAD 90000", "data": "2019-10-10", "entregue": "2019-10-15", "quantidade": 9_000.0}]
    assert tr.linha(LIN, {"ON": G}, lambda k: pos, RULE)["travas"]


def test_a_class_outside_the_market_value_does_not_change_the_line():
    lin = LIN | {"q_PN": 0.0, "emitidas_PN": 1_372_002.0, "tes_PN": 217_000.0, "me_PN": 0.0}
    out = tr.linha(lin, {"ON": G, "PN": G | {"tesouraria": 217_000.0}}, lambda k: [], RULE)
    assert out["ok"] and out["fora_do_valor"] == ["PN"] and out["delta"] == pytest.approx(10.0 * (370_000_000 - 370_000))


def test_the_note_writes_numbers_the_brazilian_way():
    assert tr.linha(LIN, {"ON": G}, lambda k: [], RULE)["notas"][0].startswith("ON: tesouraria 370.000.000 para 370.000,000")


def test_without_the_position_date_the_lock_fails_closed():
    sem = OI | {"tes_ref": None}
    out = tr.documento({"ON": sem}, [("2019-06", "ON", "2019-06-28")], lambda k: OI_POS, RULE)
    assert out["proposta"] == "leitura" and out["causa"] == "sem_data_da_posicao"
    out = tr.linha(LIN, {"ON": G | {"dt_refer": None}}, lambda k: [], RULE)
    assert not out["ok"] and "sem a data da posição" in out["fora"][0]
