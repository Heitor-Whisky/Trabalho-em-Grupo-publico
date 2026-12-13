"""Paths in manifests: relative to the project inside it, absolute with forward slashes outside (12/12/2026)."""
from pathlib import Path

import pytest

from marketdata.utils.paths import localizar, portable


def test_portable_is_relative_inside_the_root_and_absolute_outside(tmp_path):
    root = tmp_path / "projeto"
    (root / "data/live").mkdir(parents=True)
    assert portable(root / "data/live/x.parquet", root) == "data/live/x.parquet"
    outside = portable(tmp_path / "motor_execucoes/vivo_r/insumos/d.parquet", root)
    assert outside == (tmp_path / "motor_execucoes/vivo_r/insumos/d.parquet").resolve().as_posix() and "\\" not in outside


def test_localizar_acha_o_arquivo_na_raiz_em_que_ele_esta(tmp_path):
    """data/ é só local e versionado/ é o que o git guarda, com a mesma estrutura (13/12/2026): numa pasta mista cada arquivo está numa raiz."""
    from marketdata.utils.paths import buscar, localizar, localizar_texto, localizar_textos

    (tmp_path / "versionado/exports/v17").mkdir(parents=True)
    (tmp_path / "data/exports/v17").mkdir(parents=True)
    (tmp_path / "versionado/exports/v17/painel.parquet").write_text("git")
    (tmp_path / "data/exports/v17/reapresentado.parquet").write_text("local")
    assert localizar("data/exports/v17/painel.parquet", tmp_path) == tmp_path / "versionado/exports/v17/painel.parquet"
    assert localizar("data/exports/v17/reapresentado.parquet", tmp_path) == tmp_path / "data/exports/v17/reapresentado.parquet"
    assert localizar(tmp_path / "data/exports/v17/painel.parquet", tmp_path) == tmp_path / "versionado/exports/v17/painel.parquet"
    # o que ainda não existe: onde foi escrito (saída nova em data/)
    assert localizar("data/live/r6/release.json", tmp_path) == tmp_path / "data/live/r6/release.json"
    assert localizar("versionado/live/novo.json", tmp_path) == tmp_path / "versionado/live/novo.json"
    # fora das duas raízes, ou absoluto fora da raiz: como veio
    assert localizar("config/x.json", tmp_path) == tmp_path / "config/x.json"
    outside = tmp_path.parent / "motor" / "data/exports/v17/painel.parquet"
    assert localizar(outside, tmp_path) == outside
    # texto gravado (configuração, recibo): relativo continua relativo, absoluto volta absoluto
    assert localizar_texto("data/exports/v17/painel.parquet", tmp_path) == "versionado/exports/v17/painel.parquet"
    assert localizar_texto("data/exports/v17/reapresentado.parquet", tmp_path) == "data/exports/v17/reapresentado.parquet"
    assert localizar_texto(str(tmp_path / "data/exports/v17/painel.parquet"), tmp_path) == str(tmp_path / "versionado/exports/v17/painel.parquet")
    assert localizar_textos({"a": ["data/exports/v17/painel.parquet", 3], "b": "texto"}, tmp_path) == {"a": ["versionado/exports/v17/painel.parquet", 3], "b": "texto"}
    assert [p.name for p in buscar(tmp_path, "data/exports/v17", "*.parquet")] == ["painel.parquet", "reapresentado.parquet"]
    assert buscar(tmp_path, "data/exports", "v17", logical=True) == [tmp_path / "data/exports/v17"]


def test_o_git_nao_guarda_nada_em_data():
    """Nenhum arquivo rastreado sob data/: o que o git guarda fica em versionado/ (docs/operacao/VERSIONADO.md)."""
    import subprocess

    root = Path(__file__).resolve().parents[1]
    out = subprocess.run(["git", "ls-files", "data"], cwd=root, capture_output=True, text=True)
    if out.returncode:
        pytest.skip("sem git")
    assert out.stdout.split() == []


def test_o_tratamento_da_base_v17_le_o_que_foi_para_versionado():
    """config_used.json da v17 grava data/audits/.../equivalencia_escopo_b3.csv; o arquivo está em versionado/ desde 13/12/2026."""
    from marketdata.fundamentals.study import base_treatment

    root = Path(__file__).resolve().parents[1]
    source = root / "data/exports/mestrado_didatico_v17_20261030"
    if not localizar(source / "config_used.json", root).exists():
        pytest.skip("config da v17 ausente")
    _, equivalent, _ = base_treatment(root, source)
    assert equivalent.height > 0
