"""Links entre páginas que também funcionam quando a página roda sozinha (fora de st.navigation, como nos testes)."""
from __future__ import annotations

from typing import Optional

import streamlit as st

from ui import navigation


def link(page_file: str, label: Optional[str] = None, icon: Optional[str] = None) -> None:
    """st.page_link para app_pages/<arquivo>.py; sem a navegação registrada, o nome da página em texto."""
    spec = navigation.spec(page_file)
    label, icon = label or spec.title, icon or spec.icon
    try:
        st.page_link(page_file, label=label, icon=icon)
    except Exception:  # StreamlitPageNotFoundError / KeyError fora do app de várias páginas
        st.markdown(f"{icon} {label}")
