"""Paths in manifests: relative to the project inside it, absolute with forward slashes outside (12/12/2026)."""
from marketdata.utils.paths import portable


def test_portable_is_relative_inside_the_root_and_absolute_outside(tmp_path):
    root = tmp_path / "projeto"
    (root / "data/live").mkdir(parents=True)
    assert portable(root / "data/live/x.parquet", root) == "data/live/x.parquet"
    outside = portable(tmp_path / "motor_execucoes/vivo_r/insumos/d.parquet", root)
    assert outside == (tmp_path / "motor_execucoes/vivo_r/insumos/d.parquet").resolve().as_posix() and "\\" not in outside
