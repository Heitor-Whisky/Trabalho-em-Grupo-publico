"""Tesouraria em escala trocada decidida pelo balanço e pelo FRE (fase E, E5). Números do caso da Grendene (019615), DFP 2019 (90940) e ITR 3T19
(88803), da conferência T1: 370 mil ações em tesouraria lidas como 370 milhões."""
import json
from pathlib import Path

import pytest

from marketdata.live import tesouraria_prova as tp

ROOT = Path(__file__).resolve().parents[1]
RULE = tp.validate(json.loads((ROOT / tp.RULE).read_text("utf8")))
EMITIDAS = 902_160_000.0
PRECOS = [("2016-01-04", 2.2), ("2018-06-01", 9.0), ("2019-12-30", 10.6)]
BPP = [{"cons": "ind", "versao": 1, "cd": "2.03.05", "ds": "Ações em Tesouraria", "vl": -3_930.0, "escala": "MIL"}]


def _alvo(t=370_000_000.0, fator=1 / 1000):
    return {"company_id": "BR_CVM_019615", "documento": "90940", "classe": "ON", "tesouraria": t, "emitidas": EMITIDAS, "fator": fator,
            "tipo": "DFP", "dt_refer": "2019-12-31", "dt_receb": "2020-03-02", "versao": 1}


def _fre(q):
    return [{"id": "96890", "classe": "ON", "data_posicao": "2019-12-31", "entregue": "2020-05-29", "fracao": q / EMITIDAS}]


def _decidir(alvo, bpp=BPP, fre=(), precos=PRECOS):
    return tp.decidir(alvo, {"ON": alvo["tesouraria"]}, {"ON"}, lambda a: ("DFP", "2019-12-31", 1, list(bpp)), lambda classes: list(precos), list(fre), RULE)


def test_the_rule_file_is_valid():
    assert RULE["faixa_grandeza"] == [0.2, 5.0] and "composição dos vizinhos não decide" in RULE["decisao"]
    for bad in ({"faixa_grandeza": [1.2, 5.0]}, {"janela_dias": 0}, {"folga_preco": 0.5}, {"extra": 1}):
        with pytest.raises(ValueError):
            tp.validate(RULE | bad)


def test_the_balance_and_the_fre_find_the_swapped_scale():
    out = _decidir(_alvo(), fre=_fre(370_000))
    assert out["balanco"] == "alternativa" and out["fre"] == "alternativa" and out["veredito"] == "escala_trocada"
    assert out["custo_alternativa"] == pytest.approx(3_930_000 / 370_000)


def test_a_real_buyback_is_certain():
    out = _decidir(_alvo(t=370_000.0), fre=_fre(370_000))
    assert out["balanco"] == "como_esta" and out["fre"] == "como_esta" and out["veredito"] == "certa"


def test_disagreement_and_no_evidence_leave_the_document_for_reading():
    assert _decidir(_alvo(), fre=_fre(370_000_000))["veredito"] == "sem_prova"  # balance says divide, the FRE says as is: conflict
    out = _decidir(_alvo(), bpp=[], precos=[])
    assert out["veredito"] == "sem_prova" and out["balanco"] == "sem_conta" and out["fre"] == "sem_fre"
    assert _decidir(_alvo(), fre=[])["veredito"] == "escala_trocada"  # one proof is enough


def test_treasury_equal_to_issued_is_another_cause():
    out = _decidir(_alvo(t=EMITIDAS * 1.001))
    assert out["veredito"] == "outra_causa"


def test_the_fre_takes_the_nearest_decisive_position_and_skips_the_document_itself():
    far = {"id": "1", "classe": "ON", "data_posicao": "2019-03-31", "entregue": "2019-05-31", "fracao": 370_000_000 / EMITIDAS}
    near = {"id": "2", "classe": "ON", "data_posicao": "2019-12-31", "entregue": "2020-05-29", "fracao": 370_000 / EMITIDAS}
    own = near | {"id": "90940", "fracao": 370_000_000 / EMITIDAS}
    out = tp.prova_fre([far, near, own], "90940", "ON", "2019-12-31", 370_000_000 / EMITIDAS, 1 / 1000, RULE)
    assert out["fre"] == "alternativa" and out["fre_distancia"] == 0


def test_the_balance_reads_the_top_accounts_of_the_individual_first():
    linhas = [{"cons": "con", "versao": 1, "cd": "2.03.05", "ds": "Ações em Tesouraria", "vl": -9.0, "escala": "MIL"},
              {"cons": "ind", "versao": 1, "cd": "2.03.05", "ds": "Ações em Tesouraria", "vl": -5.0, "escala": "MIL"},
              {"cons": "ind", "versao": 1, "cd": "2.03.05.01", "ds": "Ações em Tesouraria ON", "vl": -5.0, "escala": "MIL"},
              {"cons": "ind", "versao": 2, "cd": "2.03.05", "ds": "Ações em Tesouraria", "vl": -7.0, "escala": "UNIDADE"}]
    assert tp.valor_tesouraria(linhas, 1)[0] == 5_000 and tp.valor_tesouraria(linhas, None)[0] == 7


def test_an_fre_document_is_judged_at_its_position_date_not_at_its_delivery():
    # Metisa 008753, FRE 7355 (E5a): 235.517 PN de 31/12/2009, entregue em 09/05/2011; o FRE seguinte dá 500 PN em 31/12/2010, depois do
    # cancelamento de 2010. Pela entrega, a posição superada parecia escala trocada; pela data da posição, o FRE anterior confirma.
    emitidas = 3_000_000.0
    alvo = {"company_id": "BR_CVM_008753", "documento": "7355", "classe": "PN", "tesouraria": 235_517.0, "emitidas": emitidas, "fator": 1 / 1000,
            "tipo": "FRE", "dt_refer": "2010-01-01", "dt_receb": "2011-05-09", "versao": 2}
    obs = [{"id": "8318", "classe": "PN", "data_posicao": "2010-12-31", "entregue": "2011-05-19", "fracao": 500 / emitidas},
           {"id": "6000", "classe": "PN", "data_posicao": "2009-12-31", "entregue": "2010-05-31", "fracao": 235_517 / emitidas}]

    def run(a):
        return tp.decidir(a, {"PN": a["tesouraria"]}, {"PN"}, lambda x: (None, None, None, []), lambda classes: [], obs, RULE)

    assert run(alvo)["fre"] == "sem_data_posicao" and run(alvo)["veredito"] == "sem_prova"
    out = run(alvo | {"tes_ref": "2009-12-31"})
    assert out["fre"] == "como_esta" and out["fre_distancia"] == 0 and out["veredito"] == "certa"


def test_the_fre_alone_proves_a_swapped_scale_only_at_the_same_date():
    # revisão do PR 110, A1: posição de 31/12/2018 mil vezes menor, documento de 31/12/2019, sem balanço: pode ser recompra real
    old = [{"id": "1", "classe": "ON", "data_posicao": "2018-12-31", "entregue": "2019-05-31", "fracao": 370_000 / EMITIDAS}]
    out = _decidir(_alvo(), bpp=[], fre=old)
    assert out["fre"] == "alternativa" and out["veredito"] == "sem_prova" and out["causa"].startswith("so_fre_de_outra_data")
    assert _decidir(_alvo(), bpp=[], fre=_fre(370_000))["veredito"] == "escala_trocada"  # same date: proof
    assert _decidir(_alvo(), fre=old)["veredito"] == "escala_trocada"  # with the balance
