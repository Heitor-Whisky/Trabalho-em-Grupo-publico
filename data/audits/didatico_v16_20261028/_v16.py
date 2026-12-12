"""Caminhos da v16 e carga de scripts de versões anteriores como módulo, para os scripts da base v16 trocarem só as constantes."""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V16 = ROOT / "data/audits/v16_20261028"
FORMATION = ROOT / "data/audits/formacao_v16_20261028/resultado/painel_formacao.parquet"
PIT = V16 / "pit/reintegrado/analytical_long.parquet"
DOCUMENTS = V16 / "documents_v16.parquet"
RELEASE = V16 / "painel/release_panel_v16.json"
PANEL = ROOT / "data/exports/v16_20261028/painel_fundamentos.parquet"
LINEAGE = O / "metadados_v16.parquet"
RUMO = "BR_CVM_023450"
RUMO_CANCELLATION = "2016-12-19"  # registro cancelado na CVM (elisão por incorporação na Rumo S.A.)


def load(path):
    """A script of an earlier version (path relative to the repository root) as a module."""
    path = ROOT / path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rename(pairs):
    """Saídas gravadas com o nome da versão anterior nesta pasta, renomeadas para a v16."""
    for a, b in pairs:
        (O / a).replace(O / b)
