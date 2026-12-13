"""A cadeia da base e os motores leem pelo caminho que a configuração gravada cita, onde o arquivo estiver hoje (13/12/2026).

A formação e a base da rodada anterior gravaram caminhos absolutos em data/research/... e data/audits/...; desde a C2 o rastreado está em
versionado/ e, desde a C1, o lido de pasta datada em versionado/insumos/. A prova do C1 no PC parou na etapa configurar-formacao porque a
existência e o sha256 eram conferidos no caminho gravado, sem localizar."""
import json
from pathlib import Path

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
