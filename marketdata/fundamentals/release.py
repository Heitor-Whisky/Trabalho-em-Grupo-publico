"""Which delivered panel a query reads, and the date rule every query shares. A release pins every file, so a study that says release="v17" keeps its numbers whatever comes later.

v17 is the academic anchor and its files never change. ``latest`` is the live release of data/live/catalogo_live.json (written by the on-demand update) and falls back to the anchor
while there is none. A folder with release.json opens too, by its absolute path: that is how a live release is checked before it is registered (marketdata/live/release.py).
A live release has a version Base X.Y in the catalog (marketdata/live/versao.py): X is the method, Y the vintage. open_release takes the number too
("3.0", "base-3.0" or "Base 3.0"): the complete release (panel and base) with it; "1.0" is v17.
MARKETDATA_ROOT points the reader at another copy of the project.
"""
import json
import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional, Union

from marketdata.utils.paths import localizar

ANCHOR = "v17"
LIVE_CATALOG = Path("data/live/catalogo_live.json")
RELEASE_FILE = "release.json"
ANCHORS = {ANCHOR: {"panel": "versionado/exports/v17_20261030/painel_fundamentos.parquet", "dictionary": "versionado/exports/v17_20261030/dicionario.parquet",
                    "companies": "versionado/exports/v17_20261030/empresas_v17.parquet", "columns": "versionado/audits/instrumento_20261031/colunas_v17.csv",
                    "knowledge": "versionado/audits/instrumento_20261031/conhecimento_celulas_v17.parquet", "restated_knowledge": "data/exports/v17_20261030/pit_vs_reapresentado.parquet",
                    "lineage": "data/audits/v17_20261030/pit/reintegrado/analytical_long.parquet", "lineage_restated": "data/audits/v17_20261030/restated/reintegrado/analytical_long.parquet",
                    "instruments": "versionado/audits/formacao_v16_20261028/candidatos_v16.csv", "ticker_windows": "versionado/research/round19/janelas_ticker_v16.csv",
                    "symbol_dates": "versionado/audits/instrumento_20261031/tickers_b3_v17.csv", "formation_rows": "data/exports/mestrado_didatico_v17_20261030/observacoes_auditadas.parquet",
                    "successions": "versionado/audits/formacao_v17_20261030/sucessoes_liquidez_v17.csv"}}
OPTIONAL_FILES = {"restated_knowledge", "formation_rows"}
ANCHOR_NUMBER = "1.0"
VERSION_NAME = re.compile(r"^(?:base[- _]?)?(\d+)\.(\d+)$", re.IGNORECASE)
ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")


class ReleaseError(ValueError):
    """The release does not exist or a file it pins is missing."""


class QueryError(ValueError):
    """The query cannot be answered as asked."""


def iso_day(value: Union[str, date, None], label: str = "data") -> Optional[str]:
    """YYYY-MM-DD, or an error. Dates are compared as text, so a date in any other form would silently open the as_of filter."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value != value:  # pandas NaT is a datetime
            raise QueryError(f"{label} inválida: {value!r}; use AAAA-MM-DD")
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and ISO_DAY.match(value):
        try:
            date.fromisoformat(value)
            return value
        except ValueError:
            pass
    raise QueryError(f"{label} inválida: {value!r}; use AAAA-MM-DD")


def project_root() -> Path:
    return Path(os.environ.get("MARKETDATA_ROOT") or Path(__file__).resolve().parents[2])


@dataclass(frozen=True)
class Release:
    name: str
    root: Path
    files: dict

    def path(self, key: str) -> Path:
        if key not in self.files:
            raise ReleaseError(f"release {self.name}: sem o arquivo {key}")
        # o catálogo e os recibos gravam data/x; o arquivo rastreado está em versionado/x desde 13/12/2026 (utils.paths.localizar)
        path = localizar(self.root / self.files[key], self.root)
        if not path.exists():
            raise ReleaseError(f"release {self.name}: arquivo ausente: {self.files[key]}")
        return path


def _live_entry(root: Path, name: str) -> Optional[tuple]:
    catalog = root / LIVE_CATALOG
    if not catalog.exists():
        return None
    live = json.loads(catalog.read_text("utf8"))
    wanted = live.get("latest") if name == "latest" else name
    return (wanted, live["releases"][wanted]) if wanted in live.get("releases", {}) else None


def list_releases(root: Optional[Path] = None) -> list:
    """The anchor first, then ``latest`` of the catalog, then the other live releases newest first, in the order they were registered (the catalog keeps it; a label is never registered twice)."""
    catalog = (Path(root) if root else project_root()) / LIVE_CATALOG
    data = json.loads(catalog.read_text("utf8")) if catalog.exists() else {}
    live, latest = list(data.get("releases", {})), data.get("latest")
    return [ANCHOR, *([latest] if latest in live else []), *[name for name in reversed(live) if name != latest]]


def _catalog(root: Path) -> dict:
    catalog = root / LIVE_CATALOG
    return json.loads(catalog.read_text("utf8")) if catalog.exists() else {}


def by_version_in(versions: dict, name: str) -> Optional[str]:
    """The release name of a version number (3.0, base-3.0, Base 3.0) among ``versions`` (the catalog's): the complete one (panel and base).
    None when ``name`` is not a number; an error when no complete release, or more than one, has it."""
    match = VERSION_NAME.match(name.strip().replace(" ", "-"))
    if not match:
        return None
    number = f"{int(match.group(1))}.{int(match.group(2))}"
    if number == ANCHOR_NUMBER:
        return ANCHOR
    found = [label for label, v in versions.items() if label != ANCHOR and v.get("numero") == number and v.get("completa")]
    if not found:
        raise ReleaseError(f"nenhuma release completa com a versão Base {number}")
    if len(found) > 1:
        raise ReleaseError(f"versão Base {number} ambígua no catálogo: {found}")
    return found[0]


def by_version(name: str, root: Optional[Path] = None) -> Optional[str]:
    """by_version_in over the live catalog."""
    return by_version_in(_catalog(Path(root) if root else project_root()).get("versoes") or {}, name)


def release_version(name: str = ANCHOR, root: Optional[Path] = None) -> Optional[dict]:
    """The version of a release as the catalog records it (marketdata/live/versao.py); v17 is Base 1.0; None for a release without one."""
    root = Path(root) if root else project_root()
    label = by_version(name, root) or name
    if label in ANCHORS:
        return {"numero": ANCHOR_NUMBER, "completa": True, "tag": "v17-final"}
    catalog = _catalog(root)
    if label == "latest":
        label = catalog.get("latest", ANCHOR)
        if label == ANCHOR:
            return release_version(ANCHOR, root)
    return (catalog.get("versoes") or {}).get(label)


def _folder_entry(name: str) -> Optional[tuple]:
    folder = Path(name)
    if not (folder.is_absolute() and (folder / RELEASE_FILE).is_file()):
        return None
    data = json.loads((folder / RELEASE_FILE).read_text("utf8"))
    return data["nome"], data["files"]


def open_release(name: str = ANCHOR, root: Optional[Path] = None) -> Release:
    root = Path(root) if root else project_root()
    name = by_version(name, root) or name
    if name in ANCHORS:
        return Release(name, root, ANCHORS[name])
    entry = _live_entry(root, name) or _folder_entry(name)
    if entry:
        if entry[0] in ANCHORS:
            raise ReleaseError(f"um release vivo não pode usar o nome da âncora: {entry[0]}")
        missing = sorted(set(ANCHORS[ANCHOR]) - OPTIONAL_FILES - set(entry[1]))
        if missing:
            raise ReleaseError(f"release {entry[0]}: sem os arquivos {missing}")
        return Release(entry[0], root, entry[1])
    if name == "latest":
        return Release(ANCHOR, root, ANCHORS[ANCHOR])
    raise ReleaseError(f"release desconhecido: {name}")
