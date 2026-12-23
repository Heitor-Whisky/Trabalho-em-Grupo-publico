"""A tabela das parcelas iguais da B3: cada linha é um registro que as coletas repetem, com contagem e prova coerentes."""
import importlib.util
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import REPEAT_KEY, REPEAT_UNREAD

TABELA = Path("versionado/live/parcelas_b3/parcelas_iguais.csv")
PASTA = Path("versionado/audits/parcelas_b3_20261223")


def classificar():
    spec = importlib.util.spec_from_file_location("classificar_parcelas", PASTA / "classificar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_a_tabela_cobre_as_repeticoes_das_coletas_com_prova_coerente():
    t = pl.read_csv(TABELA, infer_schema=False).with_columns(pl.col("n", "conta").cast(pl.Int64))
    assert not t.select(REPEAT_KEY).is_duplicated().any() and t.filter((pl.col("n") < 2) | ~pl.col("conta").is_between(1, pl.col("n"))).is_empty()
    assert set(t["prova"]) <= {"documento", "yahoo", "yahoo_uma", "outra_classe", "pendente"}
    assert t.filter(pl.col("prova").is_in(REPEAT_UNREAD) & (pl.col("conta") != 1)).is_empty()
    assert t.filter((pl.col("prova") != "pendente") & (pl.col("evidencia").fill_null("") == "")).is_empty()
    outra = t.filter(pl.col("prova") == "outra_classe")
    assert outra.filter(pl.col("evidencia").str.split(":").list.first() == pl.col("typeStock")).is_empty()  # a prova vem de outra classe, não de outro registro da mesma
    g = classificar().grupos().filter(pl.col("n") > 1).select(REPEAT_KEY + [pl.col("n").cast(pl.Int64)])
    assert g.height == t.height and g.join(t, on=REPEAT_KEY + ["n"], nulls_equal=True).height == t.height
    lidos = pl.read_csv(PASTA / "documentos.csv", infer_schema=False).with_columns(pl.col("conta").cast(pl.Int64))
    assert lidos.join(t.filter(pl.col("prova") == "documento"), on=REPEAT_KEY + ["conta"], nulls_equal=True).height == lidos.height


def test_o_total_da_data_soma_todos_os_proventos_com_a_contagem_da_tabela():
    t = pl.read_csv(TABELA, infer_schema=False)
    again = classificar().totais(t.drop("total_data"))
    assert again["total_data"].null_count() == 0 and (again["total_data"] - t["total_data"].cast(pl.Float64)).abs().max() < 1e-9
    total = t.filter((pl.col("company_id") == "BR_CVM_020362") & (pl.col("typeStock") == "ON") & (pl.col("lastDatePriorEx") == "30/04/2021"))["total_data"].cast(pl.Float64)
    assert abs(total[0] - .341616) < 1e-6  # as parcelas mais o outro provento do dia


def test_o_passo_do_yahoo_so_decide_quando_uma_combinacao_fecha():
    c = classificar().combinacoes
    assert c([(.02, 2)], .04) == [{0: 2}] and c([(.02, 2)], .02) == [{0: 1}] and c([(.02, 2)], .03) == []
    assert c([(.02, 2), (.01, 1)], .05) == [{0: 2}]
    assert len(c([(.02, 2), (.02, 2)], .06)) == 2  # duas combinações fecham: não decide
