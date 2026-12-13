"""Identity of a documentary catalog without the paths of its sources on the machine that built it (audit of 08/12/2026, finding 8, and the
independent review of PR 88, M4).

A documentary catalog (documentary accounts, documentary metadata, disclosed values) names each source by its URI, locator and sha256, and
also by ``source.local_file``, the path of the file on the machine that built the catalog. The file is proven by its sha256; the path says
only where it sits. Everything that identifies the catalog (its digest, the canonical id of a row, the lineage written in the cells and the
signature of a regeneration) uses the catalog without ``local_file``, so the same catalog in another folder or on another computer gives the
same identity and the same cells."""
import hashlib
import json
from pathlib import Path

CAMPO_LOCAL = 'local_file'


def sem_caminho_local(obj):
    """A copy of ``obj`` (dicts and lists, nested) without the key ``local_file`` of any ``source`` dict."""
    if isinstance(obj, list):
        return [sem_caminho_local(x) for x in obj]
    if isinstance(obj, dict):
        return {k: ({c: sem_caminho_local(v) for c, v in val.items() if c != CAMPO_LOCAL} if k == 'source' and isinstance(val, dict)
                    else sem_caminho_local(val)) for k, val in obj.items()}
    return obj


def digest_portavel(catalogo) -> str:
    """sha256 of the catalog (a dict) without ``source.local_file``, keys sorted."""
    return hashlib.sha256(json.dumps(sem_caminho_local(catalogo), sort_keys=True).encode()).hexdigest()


def digest_portavel_arquivo(caminho) -> str:
    """digest_portavel of a catalog file (JSON)."""
    return digest_portavel(json.loads(Path(caminho).read_text(encoding='utf8')))
