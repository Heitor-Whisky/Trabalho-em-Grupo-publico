"""Caminhos da v16.2 e carga dos scripts da base v16 (e das versões anteriores) como módulo, para os scripts da base v16.2 trocarem só as
constantes, como os da v16.1. A versão anterior é a v16.1 (D161, BASE_V161). A v16.2 só troca a política de escopo da rodada contábil
(7 entradas restritas à DRE estendidas aos fluxos e a entrada nova da Raia 1T16): documentos, contas candidatas, seleção, universo,
alertas de comparabilidade e correções de valor são os da v16."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
D16 = ROOT / "data/audits/didatico_v16_20261028"
sys.path.insert(0, str(D16))  # the v16 scripts import their own _v16 module
D161 = ROOT / "data/audits/didatico_v16_1_20261029"
V16 = ROOT / "data/audits/v16_20261028"
V162 = ROOT / "data/audits/v16_2_20261030"
FORMATION = ROOT / "data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet"
FORMATION_LOCK = ROOT / "data/audits/formacao_v16_2_20261030/linhas_alteradas_formacao_v16_2.csv"
PIT = V162 / "pit/reintegrado/analytical_long.parquet"
DOCUMENTS = V16 / "documents_v16.parquet"
RELEASE = V162 / "painel/release_panel_v16_2.json"
PANEL = ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"
LINEAGE = O / "metadados_v16_2.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v16_2_20261030"
BASE_V161 = ROOT / "data/exports/mestrado_didatico_v16_1_20261029"
RUMO = "BR_CVM_023450"
RUMO_CANCELLATION = "2016-12-19"


def load(path):
    """A script of an earlier version (path relative to the repository root) as a module."""
    path = ROOT / path
    spec = importlib.util.spec_from_file_location(path.stem + "__v16_2", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rename(pairs):
    """Outputs written with the v16 (or v15) name in this folder, renamed for v16.2."""
    for a, b in pairs:
        (O / a).replace(O / b)
