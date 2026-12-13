"""Carrega um script da base v15 (data/audits/didatico_v15_20261025) como módulo, para os scripts da v15.1 trocarem só as constantes."""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V15 = ROOT / "data/audits/didatico_v15_20261025"


def load(name):
    spec = importlib.util.spec_from_file_location(name, V15 / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rename(pairs):
    """Saídas gravadas com o nome da v15 nesta pasta, renomeadas para a v15.1."""
    for a, b in pairs:
        (O / a).replace(O / b)
