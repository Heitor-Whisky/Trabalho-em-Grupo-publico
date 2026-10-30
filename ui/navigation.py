"""Registro das páginas da interface e dos dois modos de navegação.

Com o catálogo da pesquisa (ENTREGA_FINAL/catalogo.json), a página inicial resume a entrega e a pesquisa vem primeiro.
Sem o catálogo (instalação isolada do extrator), o extrator de dados vem primeiro e as páginas de pesquisa ficam ocultas
no menu (continuam acessíveis por endereço). Os arquivos, títulos e ícones são os mesmos nos dois modos, exceto o da página inicial.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

HOME = ""
RESEARCH = "Pesquisa"
RESEARCH_TOOLS = "Ferramentas da pesquisa"
EXTRACTOR = "Extrator de dados"  # CVM, B3 e Yahoo; a legenda da barra lateral diz as fontes
LOCAL = "Dados locais"


@dataclass(frozen=True)
class PageSpec:
    file: str
    title: str
    icon: str
    group: str


PAGES = (
    PageSpec("app_pages/00_entrega.py", "Entrega atual", ":material/home:", HOME),
    PageSpec("app_pages/11_explorar.py", "Explorar base e painel", ":material/dataset:", RESEARCH),
    PageSpec("app_pages/12_resultados.py", "Resultados do estudo", ":material/query_stats:", RESEARCH),
    PageSpec("app_pages/13_tarefas.py", "Tarefas em segundo plano", ":material/schedule:", RESEARCH),
    PageSpec("app_pages/5_exportacao.py", "Exportação de dados", ":material/download:", RESEARCH_TOOLS),
    PageSpec("app_pages/10_derivados.py", "Cenários de comparabilidade", ":material/science:", RESEARCH_TOOLS),
    PageSpec("app_pages/8_liquidez_eventos.py", "Liquidez e eventos", ":material/waves:", RESEARCH_TOOLS),
    PageSpec("app_pages/7_referencia.py", "Referência externa", ":material/menu_book:", RESEARCH_TOOLS),
    PageSpec("app_pages/0_extrair.py", "Extrair e exportar", ":material/cloud_download:", EXTRACTOR),
    PageSpec("app_pages/9_controles_contabeis.py", "Consistência das contas CVM", ":material/fact_check:", EXTRACTOR),
    PageSpec("app_pages/6_atualizacao.py", "Atualização da geração local", ":material/sync:", LOCAL),
    PageSpec("app_pages/1_dashboard.py", "Painel da geração local", ":material/dashboard:", LOCAL),
    PageSpec("app_pages/2_empresa.py", "Empresa", ":material/business:", LOCAL),
    PageSpec("app_pages/3_demonstracoes.py", "Demonstrações contábeis", ":material/receipt_long:", LOCAL),
    PageSpec("app_pages/4_cotacoes.py", "Cotações", ":material/candlestick_chart:", LOCAL),
)

# o que conferir quando uma página falha, pelo grupo dela
_CATALOG_HINT = "Confira ENTREGA_FINAL/catalogo.json e os arquivos que ele aponta; a página Entrega atual mostra o que falta."
FAILURE_HINTS = {
    HOME: _CATALOG_HINT,
    RESEARCH: _CATALOG_HINT,
    RESEARCH_TOOLS: "Confira o catálogo e os caminhos informados nesta página. A Exportação de dados também lê a geração local: em Dados locais › "
                    "Atualização da geração local, confira se ela existe.",
    EXTRACTOR: "Confira os identificadores, o período e as pastas informados nesta página. O extrator não precisa do catálogo da pesquisa.",
    LOCAL: "Em uma instalação nova, use Dados locais › Atualização da geração local ou execute python -m marketdata rebuild-local "
           "quando já houver arquivos brutos.",
}

# sem o catálogo, a página inicial é a entrada do extrator
EXTRACTOR_HOME_TITLE = "Extrator de dados CVM e B3"

# páginas da geração local que mostram o ativo em foco na barra lateral
TICKER_PAGES = frozenset({"app_pages/1_dashboard.py", "app_pages/2_empresa.py", "app_pages/3_demonstracoes.py", "app_pages/4_cotacoes.py"})

GROUP_ORDER = {True: (HOME, RESEARCH, RESEARCH_TOOLS, EXTRACTOR, LOCAL), False: (HOME, EXTRACTOR, LOCAL, RESEARCH, RESEARCH_TOOLS)}


def spec(file: str) -> PageSpec:
    return next(p for p in PAGES if p.file == file)


def failure_hint(file: Optional[str], has_catalog: bool) -> str:
    """Orientação para uma página que falhou; sem o catálogo, a página inicial é a do extrator."""
    group = next((p.group for p in PAGES if p.file == file), LOCAL)
    return FAILURE_HINTS[EXTRACTOR if group == HOME and not has_catalog else group]


def build(has_catalog: bool) -> tuple[dict, dict]:
    """Seções para st.navigation e o mapa título → arquivo (st.navigation devolve outra instância da página; url_path não existe fora do servidor); sem catálogo, as páginas de pesquisa ficam ocultas no menu."""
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
            files[title] = p.file
    return sections, files
