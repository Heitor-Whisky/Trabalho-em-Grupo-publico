"""Reusable Company Selector component with search and session synchronization."""

from typing import Any, Dict, List, Optional, Tuple
import streamlit as st

from marketdata.services.company_service import CompanyService
from ui.utils.session import get_selected_ticker, set_selected_ticker


@st.cache_data(show_spinner=False, ttl=300)
def _load_cached_companies(generation: str) -> List[Dict[str, Any]]:
    """Fetch and cache list of companies for fast autocomplete."""
    svc = CompanyService()
    return svc.search_companies(limit=None)


def render_company_selector(
    key: str = "global_company_selector",
    label: str = "Selecionar Empresa / Ticker",
    show_details: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Render autocomplete company selector dropdown."""
    from marketdata.config import load_config

    companies = _load_cached_companies(str(load_config().storage.silver_dir))

    if not companies:
        st.warning("Nenhuma empresa cadastrada encontrada na base de dados.")
        return "PETR4", {}

    labels = [c["label"] for c in companies]
    current_ticker = get_selected_ticker()

    # Find matching index
    default_idx = 0
    for i, c in enumerate(companies):
        if c.get("ticker") == current_ticker:
            default_idx = i
            break

    selected_label = st.selectbox(
        label=label,
        options=labels,
        index=default_idx,
        key=key,
        help="Pesquise pelo código da ação (ex: PETR4, VALE3), razão social ou CNPJ.",
    )

    selected_idx = labels.index(selected_label) if selected_label in labels else 0
    selected_company = companies[selected_idx]
    active_ticker = (
        selected_company.get("ticker")
        or selected_company.get("cd_cvm")
        or current_ticker
    )

    # Synchronize session state
    if active_ticker != current_ticker:
        set_selected_ticker(active_ticker)

    if show_details:
        st.caption(
            f"**CNPJ**: {selected_company.get('cnpj', 'N/D')} | "
            f"**CVM**: {selected_company.get('cd_cvm', 'N/D')} | "
            f"**Setor**: {selected_company.get('sector', 'N/D')}"
        )

    return active_ticker, selected_company
