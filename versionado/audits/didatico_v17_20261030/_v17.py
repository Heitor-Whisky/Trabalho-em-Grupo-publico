"""Caminhos da v17 e carga dos scripts das versões anteriores como módulo, para os scripts da base v17 trocarem só as constantes. A versão anterior é a
v16.2 (D162, BASE_V162). Na v17 mudam a formação, o painel, a capitalização, as correções de valor, os alertas e a configuração; documentos, universo e
referência são os da v16."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
D16 = ROOT / "data/audits/didatico_v16_20261028"
sys.path.insert(0, str(D16))  # the v16 scripts import their own _v16 module
D162 = ROOT / "data/audits/didatico_v16_2_20261030"
V16 = ROOT / "data/audits/v16_20261028"
V17 = ROOT / "data/audits/v17_20261030"
CURADORIA = V17 / "curadoria"
FORMATION_DIR = ROOT / "data/audits/formacao_v17_20261030"
FORMATION = FORMATION_DIR / "resultado/painel_formacao.parquet"
PIT = V17 / "pit/reintegrado/analytical_long.parquet"
PIT_V162 = ROOT / "data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
DOCUMENTS = V16 / "documents_v16.parquet"
RELEASE = V17 / "painel/release_panel_v17.json"
PANEL = ROOT / "data/exports/v17_20261030/painel_fundamentos.parquet"
PANEL_V162 = ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"
LINEAGE = O / "metadados_v17.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030"
BASE_ANTES_PONTE = ROOT / "data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030"
BASE_V162 = ROOT / "data/exports/mestrado_didatico_v16_2_20261030"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v17_20261030"
RUMO = "BR_CVM_023450"
RUMO_CANCELLATION = "2016-12-19"
# os 5 sucessores da curadoria (curadoria/sucessoes/linhas_previstas_fase4.json, SUCCESSORS_acrescentar)
SUCCESSORS_V17 = ["BR_CVM_024929", "BR_CVM_025640", "BR_CVM_026441", "BR_CVM_026620", "BR_CVM_024252"]


def load(path):
    """A script of an earlier version (path relative to the repository root) as a module."""
    path = ROOT / path
    spec = importlib.util.spec_from_file_location(path.stem + "__v17", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rename(pairs):
    """Outputs written with the name of an earlier version in this folder, renamed for v17."""
    for a, b in pairs:
        (O / a).replace(O / b)
