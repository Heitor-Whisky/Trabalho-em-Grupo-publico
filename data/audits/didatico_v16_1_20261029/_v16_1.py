"""Caminhos da v16.1 e carga dos scripts da base v16 (e das versões anteriores) como módulo, para os scripts da base v16.1 trocarem só as
constantes. A v16.1 só troca a política de escopo da rodada contábil (12 entradas de equivalência estendidas aos fluxos): documentos,
contas candidatas, seleção, universo, alertas de comparabilidade e correções de valor são os da v16."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
D16 = ROOT / "data/audits/didatico_v16_20261028"
sys.path.insert(0, str(D16))  # the v16 scripts import their own _v16 module
V16 = ROOT / "data/audits/v16_20261028"
V161 = ROOT / "data/audits/v16_1_20261029"
FORMATION = ROOT / "data/audits/formacao_v16_1_20261029/resultado/painel_formacao.parquet"
FORMATION_LOCK = ROOT / "data/audits/formacao_v16_1_20261029/linhas_alteradas_formacao_v16_1.csv"
PIT = V161 / "pit/reintegrado/analytical_long.parquet"
DOCUMENTS = V16 / "documents_v16.parquet"
RELEASE = V161 / "painel/release_panel_v16_1.json"
PANEL = ROOT / "data/exports/v16_1_20261029/painel_fundamentos.parquet"
LINEAGE = O / "metadados_v16_1.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v16_1_20261029"
BASE_V16 = ROOT / "data/exports/mestrado_didatico_v16_20261028"
RUMO = "BR_CVM_023450"
RUMO_CANCELLATION = "2016-12-19"


def load(path):
    """A script of an earlier version (path relative to the repository root) as a module."""
    path = ROOT / path
    spec = importlib.util.spec_from_file_location(path.stem + "__v16_1", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rename(pairs):
    """Outputs written with the v16 name in this folder, renamed for v16.1."""
    for a, b in pairs:
        (O / a).replace(O / b)
