"""Página inicial. Com o catálogo da pesquisa (ENTREGA_FINAL/catalogo.json): resumo da entrega vigente, com contagens e documentação.
Sem o catálogo (instalação isolada do extrator): a entrada do extrator de dados, com os passos e os links das páginas.
Só lê arquivos JSON pequenos e cacheados: a página abre rápido mesmo com a entrega completa no disco.
"""
import streamlit as st

from marketdata.utils.paths import localizar
from ui.components import kpi, nav
from ui.utils.delivery import (catalog_path, catalog_problem, delivery_items, didactic_base, display_path, load_catalog, read_json, resolve,
                               sandbox_generation, show_catalog_problem)
from ui.utils.labels import version_label


def number(value) -> str:
    return f"{value:,}".replace(",", ".") if isinstance(value, int) else ("—" if value is None else str(value))


def extractor_home() -> None:
    st.title("Extrator de dados CVM e B3")
    st.caption("Fundamentos da CVM (ITR e DFP), cotações da COTAHIST da B3 e, opcionalmente, do Yahoo, com cobertura, manifesto e exportação em ZIP.")
    with st.container(border=True):
        st.subheader("Como usar", icon=":material/route:")
        st.markdown(
            "1. Abra **Extrair e exportar** e escolha fundamentos ou cotações e a fonte.\n"
            "2. Informe os filtros da fonte: na CVM, códigos, datas de referência, documentos, demonstrações, regime e versões; "
            "na B3, tickers, datas, mercado e BDI; no Yahoo, os símbolos do provedor.\n"
            "3. Em **Armazenamento e rede**, indique as pastas de entrada e de resultado. A opção inicial usa só arquivos locais; "
            "nada é baixado antes de **Executar consulta**.\n"
            "4. Confira a cobertura, os avisos, a amostra e o manifesto. Mudar um filtro invalida a exportação até executar de novo.\n"
            "5. Exporte o ZIP com as tabelas em CSV, Parquet ou Excel e o manifesto. **Snapshot local** reabre uma extração anterior sem rede."
        )
    st.subheader("Páginas do extrator")
    nav.link("app_pages/0_extrair.py")
    nav.link("app_pages/9_controles_contabeis.py")
    nav.link("app_pages/6_atualizacao.py")
    st.info(f"Catálogo da pesquisa não encontrado em {catalog_path()}. As páginas de pesquisa (entrega, base didática, resultados) "
            "aparecem no menu quando existe ENTREGA_FINAL/catalogo.json; o extrator funciona sem elas.", icon=":material/info:")


def research_home(catalog: dict) -> None:
    base = didactic_base()
    st.title("Entrega atual")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(f"Base {version_label(base)}" if base else "Base não indicada", icon=":material/verified:", color="primary")
        st.caption(f"Situação do catálogo: {catalog.get('status', '—')} · {display_path(catalog_path())}")

    summary = (read_json(localizar(base / "summary.json")) or {}) if base is not None else {}
    panel_path = resolve(catalog.get("panel"))
    manifest = (read_json(panel_path.parent / "manifest.json") or {}) if panel_path is not None else {}
    if summary or manifest:
        start, end = summary.get("signal_start"), summary.get("signal_end")
        kpi.metric_row([
            dict(label="Observações", value=number(summary.get("observations")), help="Linhas da amostra principal da base didática.") if summary else None,
            dict(label="Empresas", value=number(summary.get("companies"))) if summary else None,
            dict(label="Completas", value=number((summary.get("complete_by_feature_set") or {}).get("ampliado")),
                 help="Observações com todas as regressoras do conjunto ampliado.") if summary else None,
            dict(label="Linhas do painel", value=number(manifest.get("rows")),
                 help=f"Painel contábil: {number(manifest.get('companies'))} empresas · {number(manifest.get('columns'))} colunas") if manifest else None,
            dict(label="Período", value=f"{start[:4]}–{end[:4]}" if start and end else "—",
                 help=f"Datas dos sinais: de {start} a {end}" if start and end else None) if summary else None,
        ])

    st.subheader("Arquivos da entrega")
    items = delivery_items()
    columns = st.columns(2)
    for i, item in enumerate(items):
        with columns[i % 2].container(border=True):
            st.markdown(f"**{item['name']}**")
            if item["exists"]:
                st.markdown(item["detail"] or "Disponível")
            else:
                st.warning("Arquivo ou pasta não encontrado.", icon=":material/warning:")
            st.caption(display_path(item["path"]))
            readme = item.get("readme")
            if readme is not None and readme.is_file() and readme.suffix.lower() in (".md", ".txt"):
                with st.expander("Ler a documentação", icon=":material/description:"):
                    text = readme.read_text(encoding="utf-8", errors="replace")
                    if readme.suffix.lower() == ".md":
                        st.markdown(text)
                    else:
                        st.text(text)

    st.subheader("Onde continuar")
    left, right = st.columns(2)
    with left:
        nav.link("app_pages/11_explorar.py")
        st.caption("Filtra a amostra principal, o painel contábil ou o reapresentado por empresa, data e variável, e exporta o recorte.")
        nav.link("app_pages/12_resultados.py")
        st.caption("Estimação dentro e fora da amostra, básico × ampliado nas mesmas observações, cenários e funil de exclusões, na amostra principal.")
    with right:
        nav.link("app_pages/13_tarefas.py")
        st.caption("Refaz etapas da pesquisa (formação, base didática, auditoria de lacunas, portão de qualidade, estimação) fora da interface, com o log ao vivo.")
        nav.link("app_pages/5_exportacao.py")
        st.caption("Exporta cotações, fundamentos e indicadores com dicionário e manifesto.")
    st.caption("Gretl: abra base_gretl.csv ou execute abrir_no_gretl.inp a partir da pasta da base didática.")

    sandbox = sandbox_generation()
    if sandbox and sandbox["small"]:
        st.info(
            f"As páginas do grupo Dados locais usam a geração local {sandbox['generation']}, uma amostra de "
            f"{len(sandbox['tickers'])} papéis ({', '.join(sandbox['tickers'])}). Ela não é a base da pesquisa: para os dados do estudo, use as páginas acima.",
            icon=":material/science:",
        )


catalog = load_catalog()
if catalog:
    research_home(catalog)
elif catalog_problem():
    st.title("Entrega atual")
    show_catalog_problem()
else:
    extractor_home()
