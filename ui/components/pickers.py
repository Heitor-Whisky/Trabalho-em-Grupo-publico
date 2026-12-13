"""Seletores de arquivo e pasta do projeto (por padrões glob), com um campo de texto para qualquer outro caminho.

A lista é ordenada pela versão no nome (v9 < v11_4 < v12 < v12_3). Nenhum item vem escolhido de antemão (index=None):
o seletor nunca abre sozinho um arquivo pesado. Quando o campo de texto está preenchido, ele vale no lugar da lista.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional, Sequence

import streamlit as st

from ui.utils import delivery


def version_key(text: str):
    """Order by the version number in the name (v9 < v11_4 < v12 < v12_3), then by the name; a plain sort put v9 after v12."""
    m = re.search(r"_v(\d+)[a-z]*((?:_\d{1,2})*)(?:_|\.|$)", Path(text).name)  # the 8-digit date suffix is not a version part
    return ((int(m.group(1)), *(int(x) for x in m.group(2).split("_") if x)) if m else (), text)


@st.cache_data(ttl=60, show_spinner=False)
def _options(root: str, patterns: tuple[str, ...]) -> list[str]:
    base = Path(root)
    # um padrão em data/ vale também em versionado/: o que o git guarda saiu de data/ em 13/12/2026, com a mesma estrutura
    patterns = tuple(dict.fromkeys(q for p in patterns for q in ((p, "versionado/" + p[5:]) if p.startswith("data/") else (p,))))
    found = {str(p.relative_to(base)).replace("\\", "/") for pattern in patterns for p in base.glob(pattern)}
    return sorted(found, key=version_key)


def main_index(choices: Sequence[str]) -> Optional[int]:
    """A posição da configuração principal mais nova: a que termina na versão, sem sufixo de variante como _fco_antes_ponte."""
    main = [i for i, c in enumerate(choices) if re.search(r"_v\d+(_\d+)*$", Path(c).stem)]
    return main[-1] if main else (len(choices) - 1 if choices else None)


def options(*patterns: str) -> list[str]:
    """Caminhos relativos à raiz do projeto que casam com os padrões (cache de 60 s)."""
    return _options(str(delivery.project_root()), tuple(patterns))


def absolute(text: Optional[str]) -> Optional[Path]:
    if not text:
        return None
    path = Path(text.strip().strip('"'))
    return path if path.is_absolute() else delivery.project_root() / path


def existing(text: Optional[str], kind: str = "file") -> Optional[Path]:
    path = absolute(text)
    if path is None:
        return None
    return path if (path.is_file() if kind == "file" else path.is_dir()) else None


def path_picker(label: str, patterns: Sequence[str], *, key: str, text_key: str, catalog_keys: Iterable[str] = (),
                kind: str = "file", parent: bool = False, help: Optional[str] = None, text_label: Optional[str] = None,
                text_value: Optional[str] = None) -> Optional[str]:
    """Lista do projeto + campo "Outro caminho"; devolve o texto do caminho escolhido (o campo vence quando preenchido).

    parent=True lista as pastas que contêm os arquivos encontrados (por exemplo, a pasta de um manifest.json).
    catalog_keys põe primeiro os caminhos do catálogo da entrega, marcados como "(entrega atual)".
    """
    found = options(*patterns)
    if parent:
        found = sorted({str(Path(p).parent).replace("\\", "/") for p in found}, key=version_key)
    current = []
    for name in catalog_keys:
        path = delivery.catalog_file(name)
        if path is not None and (path.is_file() if kind == "file" else path.is_dir()):
            try:
                current.append(str(path.relative_to(delivery.project_root())).replace("\\", "/"))
            except ValueError:
                current.append(str(path))
    choices = list(dict.fromkeys(current + found))
    tag = set(current)
    if text_value is not None and text_key not in st.session_state:
        st.session_state[text_key] = text_value
    chosen = None
    if choices:
        chosen = st.selectbox(label, choices, index=None, key=key, placeholder="Escolha um arquivo do projeto" if kind == "file" else "Escolha uma pasta do projeto",
                              format_func=lambda p: f"{p} (entrega atual)" if p in tag else p, help=help)
    else:
        st.caption(f"{label}: nenhum item encontrado no projeto; informe o caminho abaixo.")
    typed = st.session_state.get(text_key) or ""
    with st.expander("Outro caminho", expanded=bool(typed) or not choices):
        typed = st.text_input(text_label or f"{label} (caminho)", key=text_key, help="Caminho absoluto ou relativo à raiz do projeto; vale no lugar da lista.")
    return typed.strip() or chosen
