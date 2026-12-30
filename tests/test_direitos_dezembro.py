"""O comando que decide, com o pregão de 04/01/2027, as linhas dos direitos de subscrição de dezembro de 2026."""
import importlib.util
from datetime import date
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/fila_mercado_20261229"
SPEC = importlib.util.spec_from_file_location("montar_direitos", PASTA / "montar_direitos.py")
md = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(md)
D = [date(2026, 10, 1), date(2026, 12, 1), date(2026, 12, 2), date(2027, 1, 4)]
X = {"company_id": "A", "formation_date": "2026-09-30", "simbolo_b3": "XXXX3.B3", "dia_ex": "2026-12-02", "novas_por_acao": "0.5", "direito": "XXXX1",
     "provento_do_dia_ex": "1", "documento": "aviso", "sha256": "a" * 64, "motivo": "nota"}


def decidir(yahoo=0.2, preco=2.0, provento=1.0, pregao="2026-12-30", **x):
    barras = pl.DataFrame({"provider_symbol": "XXXX3.B3", "date": D, "close": [10.0, 12.0, 11.0, 11.0], "adjusted_close": [10.0, 12.0, 11.0, 11.0],
                           "adjustment_segment": [0, 0, 1, 1],
                           "break_reason": [None, None, "spinoff_or_subscription", None], "volume": [100] * 4, "cash_per_share": [0.0, 0.0, provento, 0.0]})
    precos = pl.DataFrame({"provider_symbol": "XXXX3.SA", "date": [D[0], D[-1]], "adjusted_close": [10.0, 10 * (1 + yahoo)]})
    pregoes = pl.DataFrame({"ticker": "XXXX1", "date": ["2026-12-02", pregao], "close_raw": [9.0, preco], "quote_factor": [1, 1]})
    return md.decidir({**X, **x}, barras, precos, pregoes, D[0], D[-1])


def test_the_row_enters_only_when_the_rule_changes_the_return():
    linha, medida = decidir()
    # 10 para 12, o direito de 0,5 x 2, e o juro de 1 no mesmo dia
    assert medida["retorno_regra"] == pytest.approx(0.3) and medida["destino"] == "corrigir"
    assert (linha["decisao"], linha["preco_do_direito"], linha["preco_em"], linha["fator_cotacao"]) == ("corrigir", "2", "2026-12-30", None)
    assert decidir(yahoo=0.295)[1]["destino"] == "fica_no_yahoo"
    # o fechamento depois da saída não conta, e o de um dia antes vale
    assert decidir(pregao="2027-01-05")[0]["preco_do_direito"] == "9"


def test_a_right_that_measures_nothing_suspends():
    linha, medida = decidir(preco=0.01, novas_por_acao="20")
    assert linha["decisao"] == medida["destino"] == "suspender" and "um tique vale 1,67 pontos" in linha["motivo"]
    linha, medida = decidir(direito="XXXX2")
    assert linha["decisao"] == "suspender" and linha["preco_do_direito"] is None and "não teve negócio" in linha["motivo"]


def test_the_missing_distribution_of_the_ex_day_stops():
    with pytest.raises(SystemExit, match="não traz o mês inteiro"):
        decidir(provento=0.0)


def test_the_notices_of_december_are_not_in_the_table_yet():
    lidos = pl.read_csv(PASTA / "direitos_dezembro.csv", infer_schema_length=0)
    assert lidos.columns == list(X) and lidos["simbolo_b3"].to_list() == ["SMFT3.B3", "JFEN3.B3", "ASAI3.B3", "PGMN3.B3"]
    assert lidos["sha256"].str.len_chars().eq(64).all()
