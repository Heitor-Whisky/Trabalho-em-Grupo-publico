"""A lista do EBITDA divulgado a ler (marketdata/live/ebitda_coleta/lista.py), num painel pequeno feito à mão: o que entra, o que sai e por quê, e as
mesmas listas de medir_vazias.py, o script de 24/12/2026. Os dois exercícios já lidos são da coleta versionada da 6a."""
import csv
import subprocess
import sys
import zipfile
from pathlib import Path

import polars as pl
import pytest

from marketdata.live.ebitda_coleta import lista

ROOT = Path(__file__).resolve().parents[1]
ANTIGO = ROOT / "versionado/audits/ebitda_6b_20261224/medir_vazias.py"
REL, DF = "Press-release", "Demonstrações Financeiras Anuais Completas"
DIVERGE = dict(ebit=100.0, dda_dva=50.0, dda_dfc_candidate=20.0)
# (companhia, data, medida, células): o que não é dado fica vazio
PAINEL = [
    ("BR_CVM_000001", "2015-12-31", "ttm", DIVERGE),  # releases em português e inglês, e demonstração: só o português
    ("BR_CVM_000002", "2015-12-31", "ttm", DIVERGE | {"ebitda_estimated": 150.0}),  # as fontes discordam mesmo com estimativa; só release em inglês
    ("BR_CVM_000003", "2015-12-31", "ttm", DIVERGE | {"dda_dfc_candidate": None}),  # sem DFC nem estimativa; só a demonstração
    ("BR_CVM_000004", "2015-12-31", "ttm", DIVERGE | {"ebitda": 150.0}),  # já tem EBITDA
    ("BR_CVM_000005", "2015-12-31", "ttm", DIVERGE | {"dda_dfc_candidate": 49.6, "ebitda_estimated": 150.0}),  # só estimado: diferença de 0,8%
    ("BR_CVM_000006", "2015-12-31", "ttm", {"ebit": 100.0, "dda_dfc_candidate": 20.0}),  # sem DVA
    ("BR_CVM_000007", "2015-12-31", "ttm", DIVERGE | {"ebit": None}),  # sem EBIT
    ("BR_CVM_000008", "2015-12-31", "ttm", DIVERGE),  # vazia, sem documento na janela
    ("BR_CVM_000009", "2014-03-31", "quarter", DIVERGE),  # trimestre: só o release do período
    ("BR_CVM_000009", "2014-06-30", "ttm", DIVERGE),  # 12 meses fora de dezembro: não é lido pelo exercício
    ("BR_CVM_020494", "2015-12-31", "ttm", DIVERGE),  # já lido na 6a, com release
    ("BR_CVM_004537", "2013-12-31", "ttm", DIVERGE),  # já lido na 6a, sem valor, só com a demonstração
]
# (companhia, tipo, referência, entrega, assunto, protocolo)
DOCS = [
    ("1", REL, "2015-12-31", "2016-02-20", "Release 4T15", "pt1"), ("1", REL, "2015-12-31", "2016-02-20", "4Q15 Earnings Release", "en1"),
    ("1", DF, "2015-12-31", "2016-02-20", "", "df1"),
    ("2", REL, "2015-12-31", "2016-06-29", "Versão em inglês", "en2"),  # 181 dias
    ("3", DF, "2015-12-31", "2016-03-10", "", "df3"),
    *[(str(n), REL, "2015-12-31", "2016-02-20", "Release", f"nao{n}") for n in (4, 5, 6, 7)],
    ("8", REL, "2015-12-31", "2016-06-30", "Release", "tarde8"), ("8", REL, "2016-03-31", "2016-05-10", "Release 1T16", "seguinte8"),
    ("9", REL, "2014-03-31", "2014-07-29", "Release 1T14", "tri9"), ("9", REL, "2014-03-31", "2014-07-30", "Release 1T14", "tarde9"),  # 120 e 121 dias
    ("9", DF, "2014-03-31", "2014-05-10", "", "df9"), ("9", REL, "2014-06-30", "2014-08-10", "Release 2T14", "ttm9"),
    ("20494", REL, "2015-12-31", "2016-03-08", "Release", "lido1"), ("4537", DF, "2013-12-31", "2014-03-08", "", "lido2"),
]


@pytest.fixture
def insumos(tmp_path):
    linhas = [dict.fromkeys(lista.MEDIDAS) | {"company_id": c, "reference_date": d} | {f"{k}_{m}": v for k, v in celulas.items()} for c, d, m, celulas in PAINEL]
    # a data vem como texto no painel e como data na base: as duas formas têm de casar
    pl.DataFrame(linhas, schema=dict.fromkeys(lista.K, pl.String) | dict.fromkeys(lista.MEDIDAS, pl.Float64)).write_parquet(tmp_path / "painel.parquet")
    pl.DataFrame({"company_id": ["BR_CVM_000003"], "reference_date": ["2015-12-31"]}).with_columns(pl.col("reference_date").str.to_date()).write_parquet(tmp_path / "base.parquet")
    pl.DataFrame({"company_id": ["BR_CVM_000001", "BR_CVM_000001", "BR_CVM_000003"], "DT_REFER": ["2015-12-31"] * 3,
                  "DT_RECEB": ["2016-04-01", "2016-02-20", "2016-03-09"]}).write_parquet(tmp_path / "documentos.parquet")
    (tmp_path / "ipe").mkdir()
    for ano in (2013, 2014, 2015, 2016):
        corpo = [";".join(lista.IPE)] + [";".join([c, "Dados Econômico-Financeiros", tipo, entrega, ref, assunto, "1", prot, f"https://x/{prot}"])
                                         for c, tipo, ref, entrega, assunto, prot in DOCS if entrega.startswith(str(ano))]
        with zipfile.ZipFile(tmp_path / f"ipe/ipe_cia_aberta_{ano}.zip", "w") as z:
            z.writestr(f"ipe_cia_aberta_{ano}.csv", "\n".join(corpo).encode("latin1"))
    return tmp_path


def _args(p, saida):
    return ["--painel", str(p / "painel.parquet"), "--base", str(p / "base.parquet"), "--documentos", str(p / "documentos.parquet"), "--ipe", str(p / "ipe"),
            "--saida", str(p / saida)]


def _lista(p, nome):
    with (p / f"{nome}.csv").open(encoding="utf-8", newline="") as f:
        return [(r["protocolo"], r["na_base"], r["conhecido_na_entrega"]) for r in csv.DictReader(f)]


def test_the_list_has_only_what_is_left_to_read(insumos):
    lista.main(_args(insumos, "novo"))
    # a amostra primeiro, depois os releases; conhecido só com a entrega até a primeira entrega da própria DFP
    assert _lista(insumos / "novo", "documentos_dezembro") == [("df3", "true", "false"), ("pt1", "false", "true"), ("en2", "false", "false")]
    assert _lista(insumos / "novo", "documentos_trimestres") == [("tri9", "false", "false")]


def test_same_lists_as_the_script_of_24_12(insumos):
    lista.main(_args(insumos, "novo"))
    subprocess.run([sys.executable, "-X", "utf8", str(ANTIGO), *_args(insumos, "antigo")], check=True, capture_output=True)
    for nome in ("documentos_dezembro.csv", "documentos_trimestres.csv"):
        assert (insumos / "novo" / nome).read_bytes() == (insumos / "antigo" / nome).read_bytes(), nome


def test_a_new_reading_leaves_the_list(insumos):
    (insumos / "leitura.csv").write_text("company_id,exercicio\nBR_CVM_000001,2015\n", encoding="utf-8-sig")
    a = [insumos / n for n in ("painel.parquet", "base.parquet", "documentos.parquet", "ipe", "novo")]
    r = lista.listar(*a, leituras=[*ROOT.glob(lista.LEITURAS), insumos / "leitura.csv"])
    assert [x[0] for x in _lista(insumos / "novo", "documentos_dezembro")] == ["df3", "en2"] and r["dezembro"]["ja_lidas"] == 3


def test_the_versioned_readings_are_found():
    assert ROOT / "versionado/audits/ebitda_divulgado_calibracao_20261129/coleta_final/coleta.csv" in list(ROOT.glob(lista.LEITURAS))


def test_stops_on_a_bad_input(insumos):
    painel = pl.read_parquet(insumos / "painel.parquet")
    painel.drop("dda_dva_ttm", "ebitda_quarter").write_parquet(insumos / "painel.parquet")
    with pytest.raises(SystemExit, match=r"painel.parquet sem as colunas \['dda_dva_ttm', 'ebitda_quarter'\]"):
        lista.main(_args(insumos, "novo"))
    pl.concat([painel, painel.head(1)]).write_parquet(insumos / "painel.parquet")
    with pytest.raises(SystemExit, match="1 linhas com companhia e data repetidas"):
        lista.main(_args(insumos, "novo"))
    painel.write_parquet(insumos / "painel.parquet")
    (insumos / "ipe/ipe_cia_aberta_2016.zip").unlink()  # os releases de dezembro de 2015 saem em 2016
    with pytest.raises(SystemExit, match=r"sem o ipe_cia_aberta de \[2016\]"):
        lista.main(_args(insumos, "novo"))
    assert not (insumos / "novo").exists()
