"""Registro das páginas da interface e dos dois modos de navegação.

Com o catálogo da pesquisa (ENTREGA_FINAL/catalogo.json), a página inicial resume a entrega e a pesquisa vem primeiro.
Sem o catálogo (instalação isolada do extrator), o extrator de dados vem primeiro e as páginas de pesquisa ficam ocultas
no menu (continuam acessíveis por endereço). Os arquivos, títulos e ícones são os mesmos nos dois modos, exceto o da página inicial.
"""
from __future__ import annotations

from dataclasses import dataclass

HOME = ""
RESEARCH = "Pesquisa"
RESEARCH_TOOLS = "Ferramentas da pesquisa"
EXTRACTOR = "Extrator de dados (CVM, B3, Yahoo)"
LOCAL = "Dados locais"


@dataclass(frozen=True)
class PageSpec:
    file: str
    title: str
    icon: str
    group: str


PAGES = (
    PageSpec("pages/00_entrega.py", "Entrega atual", ":material/home:", HOME),
    PageSpec("pages/11_explorar.py", "Explorar base e painel", ":material/dataset:", RESEARCH),
    PageSpec("pages/12_resultados.py", "Resultados do estudo", ":material/query_stats:", RESEARCH),
    PageSpec("pages/13_tarefas.py", "Tarefas em segundo plano", ":material/schedule:", RESEARCH),
    PageSpec("pages/5_exportacao.py", "Exportação de dados", ":material/download:", RESEARCH_TOOLS),
    PageSpec("pages/10_derivados.py", "Cenários de comparabilidade", ":material/science:", RESEARCH_TOOLS),
    PageSpec("pages/8_liquidez_eventos.py", "Liquidez e eventos", ":material/waves:", RESEARCH_TOOLS),
    PageSpec("pages/7_referencia.py", "Referência externa", ":material/menu_book:", RESEARCH_TOOLS),
    PageSpec("pages/0_extrair.py", "Extrair e exportar", ":material/cloud_download:", EXTRACTOR),
    PageSpec("pages/9_controles_contabeis.py", "Consistência das contas CVM", ":material/fact_check:", EXTRACTOR),
    PageSpec("pages/6_atualizacao.py", "Atualização da geração local", ":material/sync:", LOCAL),
    PageSpec("pages/1_dashboard.py", "Painel da geração local", ":material/dashboard:", LOCAL),
    PageSpec("pages/2_empresa.py", "Empresa", ":material/business:", LOCAL),
    PageSpec("pages/3_demonstracoes.py", "Demonstrações contábeis", ":material/receipt_long:", LOCAL),
    PageSpec("pages/4_cotacoes.py", "Cotações", ":material/candlestick_chart:", LOCAL),
)

# sem o catálogo, a página inicial é a entrada do extrator
EXTRACTOR_HOME_TITLE = "Extrator de dados CVM e B3"

# páginas da geração local que mostram o ativo em foco na barra lateral
TICKER_PAGES = frozenset({"pages/1_dashboard.py", "pages/2_empresa.py", "pages/3_demonstracoes.py", "pages/4_cotacoes.py"})

GROUP_ORDER = {True: (HOME, RESEARCH, RESEARCH_TOOLS, EXTRACTOR, LOCAL), False: (HOME, EXTRACTOR, LOCAL, RESEARCH, RESEARCH_TOOLS)}


def spec(file: str) -> PageSpec:
    return next(p for p in PAGES if p.file == file)


def build(has_catalog: bool) -> tuple[dict, dict]:
    """Seções para st.navigation e o mapa url_path → arquivo (st.navigation devolve outra instância da página); sem catálogo, as páginas de pesquisa ficam ocultas no menu."""
    import streamlit as st

    sections: dict[str, list] = {}
    files = {}
    hidden = set() if has_catalog else {RESEARCH, RESEARCH_TOOLS}
    for group in GROUP_ORDER[has_catalog]:
        for p in (p for p in PAGES if p.group == group):
            title = p.title if has_catalog or p.group != HOME else EXTRACTOR_HOME_TITLE
            page = st.Page(p.file, title=title, icon=p.icon if has_catalog or p.group != HOME else ":material/cloud_download:", default=p.group == HOME,
                           visibility="hidden" if group in hidden else "visible")
            sections.setdefault(group, []).append(page)
            files[page.url_path] = p.file
    return sections, files
