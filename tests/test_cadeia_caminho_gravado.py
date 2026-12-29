"""A cadeia da base e os motores leem pelo caminho que a configuração gravada cita, onde o arquivo estiver hoje (13/12/2026).

A formação e a base da rodada anterior gravaram caminhos absolutos em data/research/... e data/audits/...; desde a C2 o rastreado está em
versionado/ e, desde a C1, o lido de pasta datada em versionado/insumos/. A prova do C1 no PC parou na etapa configurar-formacao porque a
existência e o sha256 eram conferidos no caminho gravado, sem localizar."""
import re
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.cadeia_base import comum
from marketdata.cadeia_base.config import Cadeia


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETDATA_ROOT", str(tmp_path))
    (tmp_path / "versionado/research/cdi_x").mkdir(parents=True)
    (tmp_path / "versionado/research/cdi_x/cdi.parquet").write_text("cdi")
    (tmp_path / "data/live/r5").mkdir(parents=True)
    (tmp_path / "data/live/r5/painel.parquet").write_text("painel")
    return tmp_path


def test_sha_e_chave_seguem_o_arquivo_que_foi_para_versionado(raiz):
    gravado = (raiz / "data/research/cdi_x/cdi.parquet").as_posix()  # como o manifest anterior a 13/12/2026 gravou
    assert comum.real(gravado) == raiz / "versionado/research/cdi_x/cdi.parquet"
    assert comum.sha(gravado) == comum.sha(raiz / "versionado/research/cdi_x/cdi.parquet")
    c = type("C", (), {"ROOT": raiz})()
    # o manifest antigo (data/, absoluto) e o novo (versionado/, relativo) dão a mesma chave
    assert comum.key(c, gravado) == comum.key(c, "versionado/research/cdi_x/cdi.parquet") == "versionado/research/cdi_x/cdi.parquet"
    assert comum.lookup(c, {gravado: "s"}, "versionado/research/cdi_x/cdi.parquet") == "s"
    # o que não mudou de lugar fica igual; fora do projeto e "C:/..." fora do Windows também
    assert comum.real(raiz / "data/live/r5/painel.parquet") == raiz / "data/live/r5/painel.parquet"
    assert comum.real("C:/motor_execucoes/vivo/x.parquet") == Path("C:/motor_execucoes/vivo/x.parquet")
    assert comum.real("config/x.json") == Path("config/x.json")


def test_caminho_absoluto_da_configuracao_da_cadeia_tambem_e_localizado(raiz):
    c = Cadeia.__new__(Cadeia)
    c.ROOT = raiz
    assert c.path((raiz / "data/research/cdi_x/cdi.parquet").as_posix()) == raiz / "versionado/research/cdi_x/cdi.parquet"
    assert c.path("C:/motor_execucoes/vivo") == Path("C:/motor_execucoes/vivo")


def test_motores_resolvem_o_insumo_por_localizar():
    """formation_panel e estimation_preparation resolvem cada insumo por localizar; o texto da configuração não muda."""
    import inspect

    from marketdata.services import estimation_preparation, formation_panel

    assert "localizar((config_path.parent / p).resolve())" in inspect.getsource(formation_panel)
    assert "localizar((config_path.parent/p).resolve())" in inspect.getsource(estimation_preparation.execute)


def _mudou_de_pasta(raiz, nome, tabela):
    """Grava a tabela em versionado/ e devolve o caminho em data/ que a configuração anterior a 13/12/2026 cita, que não existe mais."""
    onde = raiz / "versionado/research/antiga" / nome
    onde.parent.mkdir(parents=True, exist_ok=True)
    tabela.write_csv(onde) if onde.suffix == ".csv" else tabela.write_parquet(onde)
    citado = raiz / "data/research/antiga" / nome
    assert not citado.exists()
    return citado.as_posix()


def test_capitalizacao_le_a_tabela_gravada_onde_ela_esta(raiz):
    """O quarto ensaio da base 4.0 (29/12/2026) parou em conferir-formacao-capitalizacao, que abria o caminho gravado sem localizar."""
    from marketdata.cadeia_base import capitalizacao

    tabela = pl.DataFrame({"company_id": ["1", "1"], "ano_mes": ["2020-01", "2020-01"], "finalidade": ["mensal", "outra"], "me_documental": [10.0, 20.0]})
    citado = _mudou_de_pasta(raiz, "cap.parquet", tabela)
    assert capitalizacao.monthly(citado, ["market_value"]).rows() == [("1", "2020-01", 10.0)]


@pytest.mark.parametrize("nome", ["precos.parquet", "fatores.csv"])
def test_mercado_compara_com_o_arquivo_gravado_onde_ele_esta(raiz, nome):
    from marketdata.cadeia_base import mercado

    antes = pl.DataFrame({"date": ["2026-01-02"], "v": ["1"]})
    depois = raiz / f"data/research/nova/{nome}"
    depois.parent.mkdir(parents=True)
    novo = pl.concat([antes, pl.DataFrame({"date": ["2026-01-05"], "v": ["2"]})])
    novo.write_csv(depois) if depois.suffix == ".csv" else novo.write_parquet(depois)
    citado = _mudou_de_pasta(raiz, nome, antes)
    assert mercado.begins_with(depois, citado)
    assert not mercado.begins_with(citado, depois)


def test_mercado_le_os_precos_gravados_onde_eles_estao(raiz):
    from marketdata.cadeia_base import mercado

    dia = date(2026, 1, 2)
    precos = pl.DataFrame({"provider_symbol": ["AAA3.SA"], "date": [dia], "adjusted_close": [1.0]})
    series = pl.DataFrame({"provider_symbol": ["BBB3.B3"], "date": [dia], "close": [2.0], "adjusted_close": [2.0], "volume": [1.0], "price_source": ["b3"],
                           "adjustment_segment": ["1"]})
    cfg = {"inputs": {"prices": _mudou_de_pasta(raiz, "precos.parquet", precos), "supplementary_prices": _mudou_de_pasta(raiz, "series.parquet", series)}}
    assert mercado.bars_of(cfg, pl.DataFrame({"date": [dia]})).sort("provider_symbol").rows() == [("AAA3.SA", "2026-01-02", 1.0), ("BBB3.B3", "2026-01-02", 2.0)]


@pytest.mark.parametrize("modulo", ["capitalizacao", "mercado", "retornos", "sinais", "decisoes"])
def test_nenhuma_etapa_abre_insumo_gravado_sem_localizar(modulo):
    """Quem abre um insumo que a configuração anterior cita passa por real() ou c.path(): os rótulos de alerta, as sucessões e as correções de retorno
    entram pelo meio das etapas, sem função própria."""
    import importlib
    import inspect

    fonte = inspect.getsource(importlib.import_module(f"marketdata.cadeia_base.{modulo}"))
    assert re.findall(r"""(?:read_(?:csv|parquet)|load_return_corrections|Path)\((?:cfg|before|after)\["inputs"\]""", fonte) == []
    assert "load_return_corrections(old)" not in fonte and "pl.read_csv(path, infer_schema_length=0) if path" not in fonte
