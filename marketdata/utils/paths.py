"""Paths as manifests record them: relative to the project root when the file is inside it, so that a manifest names the same file on any
machine and in any folder of the project; absolute, with forward slashes, when the file is outside (staging in C:/motor_execucoes)."""
import json
import os
from pathlib import Path


def project_root() -> Path:
    return Path(os.environ.get("MARKETDATA_ROOT") or Path(__file__).resolve().parents[2]).resolve()


def portable(path, root=None) -> str:
    """``path`` relative to ``root`` (the project root by default) when inside it; otherwise absolute. Always forward slashes."""
    p = Path(path).resolve()
    try:
        return p.relative_to(Path(root).resolve() if root is not None else project_root()).as_posix()
    except ValueError:
        return p.as_posix()


# Raiz versionada (13/12/2026, fase C2 do plano): o que o git guarda e antes ficava sob data/ (forçado com git add -f) está em
# versionado/, com a mesma estrutura de pastas; data/ é só local (saídas, catálogo vivo, releases) e fica fora do git inteiro.
# Muitas pastas são mistas no PC: o arquivo rastreado foi para versionado/ e o resto ficou em data/, no mesmo caminho relativo.
VERSIONED = "versionado"
_LOCAL = "data"
_MOVIDOS = None


def localizar(path, root=None) -> Path:
    """O arquivo ou pasta de ``path`` onde ele existe: em versionado/ se o git o guarda, senão em data/ (o mesmo caminho abaixo de cada raiz).

    ``path`` é como o código ou a configuração o grava: ``data/x`` ou ``versionado/x``, relativo à raiz (``root``, a do projeto por
    padrão) ou absoluto dentro dela. Outro caminho volta como veio (relativo à raiz quando relativo): um absoluto fora da raiz, como o
    staging em C:/motor_execucoes, que tem a sua própria data/, nunca é trocado. Quando não existe em nenhuma das duas, volta o de
    versionado/ se foi escrito assim, senão o de data/: quem grava uma saída nova escreve em data/.

    Numa pasta mista o arquivo rastreado está numa raiz e o resto na outra: localize o arquivo, não a pasta."""
    base = Path(root).resolve() if root is not None else project_root()
    p = Path(path)
    text = p.as_posix() if not p.is_absolute() else str(p.resolve()).replace("\\", "/")
    prefix = base.as_posix() + "/"
    if p.is_absolute():
        if not text.startswith(prefix):
            return p
        text = text[len(prefix):]
    head, _, tail = text.partition("/")
    if head not in (_LOCAL, VERSIONED) or not tail:
        return p if p.is_absolute() else base / p
    versioned, local = base / VERSIONED / tail, base / _LOCAL / tail
    if versioned.exists():
        return versioned
    if local.exists():
        return local
    moved = _movido(tail)
    if moved is not None and (base / VERSIONED / moved).exists():
        return base / VERSIONED / moved
    return versioned if head == VERSIONED else local


def _movidos() -> dict:
    """O mapa caminho antigo → novo dos arquivos que saíram de pasta datada (config/insumos.json, "movidos"; tarefa C1 de 13/12/2026)."""
    global _MOVIDOS
    if _MOVIDOS is None:
        registro = Path(__file__).resolve().parents[2] / "config" / "insumos.json"
        _MOVIDOS = json.loads(registro.read_text(encoding="utf-8")).get("movidos", {}) if registro.exists() else {}
    return _MOVIDOS


def _movido(tail: str):
    """O caminho novo (abaixo de versionado/) de ``tail`` (abaixo de data/ ou versionado/), pela entrada mais longa do mapa que o contém; None se não foi movido."""
    chave = max((k for k in _movidos() if tail == k or tail.startswith(k + "/")), key=len, default=None)
    return None if chave is None else _movidos()[chave] + tail[len(chave):]


def localizar_texto(text: str, root=None) -> str:
    """Um caminho gravado como texto (numa configuração, num manifesto, num recibo), trocado para onde o arquivo está agora quando ele foi de
    data/ para versionado/; outro texto volta igual. Relativo continua relativo; absoluto volta como ``str(Path)`` (barras do sistema)."""
    if not isinstance(text, str) or not text:
        return text
    base = Path(root).resolve() if root is not None else project_root()
    norm = text.replace("\\", "/")
    prefix = base.as_posix() + "/"
    if norm.startswith(prefix):
        rel = norm[len(prefix):]
    elif norm.startswith(_LOCAL + "/") and not os.path.isabs(text):
        rel = None
    else:
        return text
    if rel is not None:
        if not rel.startswith(_LOCAL + "/"):
            return text
        found = localizar(base / rel, base)
        return str(found) if found != base / rel else text
    found = localizar(norm, base)
    return found.relative_to(base).as_posix() if found.parts[len(base.parts)] == VERSIONED else text


def localizar_textos(value, root=None):
    """``localizar_texto`` em todo texto de um valor JSON (dicionários e listas, recursivo)."""
    if isinstance(value, dict):
        return {k: localizar_textos(v, root) for k, v in value.items()}
    if isinstance(value, list):
        return [localizar_textos(v, root) for v in value]
    return localizar_texto(value, root) if isinstance(value, str) else value


def buscar(root, folder, pattern: str, logical: bool = False) -> list:
    """``glob(pattern)`` da pasta ``folder`` (``data/x``) nas duas raízes, versionado/ e data/: cada caminho uma vez, em ordem, o de versionado/
    quando está nas duas. Com ``logical`` volta o caminho escrito sob data/ (para uma pasta mista, cujos arquivos se leem com ``localizar``)."""
    base = Path(root).resolve() if root is not None else project_root()
    text = Path(folder).as_posix()
    head, _, tail = text.partition("/")
    if head not in (_LOCAL, VERSIONED):
        raise ValueError(f"buscar: a pasta deve começar por data/ ou versionado/: {folder}")
    hits = {}
    for top in (VERSIONED, _LOCAL):
        start = base / top / tail
        for p in start.glob(pattern):
            hits.setdefault(p.relative_to(start).as_posix(), p)
    return [base / _LOCAL / tail / rel if logical else hits[rel] for rel in sorted(hits)]
