"""Entrega atual da pesquisa: o que está no catálogo (ENTREGA_FINAL/catalogo.json), com contagens e documentação."""
import streamlit as st

from ui.utils.delivery import catalog_path, delivery_items, load_catalog, sandbox_generation

st.title("Entrega atual da pesquisa")
catalog = load_catalog()
if not catalog:
    st.info(f"Catálogo da entrega não encontrado em {catalog_path()}. As páginas de pesquisa precisam dele para achar o painel e a base.")
    st.stop()
st.caption(f"Catálogo: {catalog_path()} · situação: {catalog.get('status', '—')}")

items = delivery_items()
columns = st.columns(2)
for i, item in enumerate(items):
    with columns[i % 2].container(border=True):
        st.markdown(f"**{item['name']}**")
        if item["exists"]:
            st.write(item["detail"] or "Disponível")
        else:
            st.warning("Arquivo ou pasta não encontrado.")
        st.caption(str(item["path"]))
        readme = item.get("readme")
        if readme is not None and readme.is_file() and readme.suffix.lower() in (".md", ".txt"):
            with st.expander("Ler a documentação"):
                text = readme.read_text(encoding="utf-8", errors="replace")
                if readme.suffix.lower() == ".md":
                    st.markdown(text)
                else:
                    st.text(text)

st.subheader("Onde continuar")
st.markdown(
    "- **Explorar base e painel:** filtra a amostra principal, o painel contábil ou o reapresentado por empresa, data e variável, e exporta o recorte.\n"
    "- **Resultados do estudo:** estimação dentro e fora da amostra, comparação do básico com o ampliado nas mesmas observações, cenários e funil de exclusões.\n"
    "- **Gretl:** abra `base_gretl.csv` ou execute `abrir_no_gretl.inp` a partir da pasta da base didática."
)

sandbox = sandbox_generation()
if sandbox and sandbox["small"]:
    st.info(
        f"As páginas Visão Geral e Análise Financeira usam a geração local {sandbox['generation']}, uma amostra de "
        f"{len(sandbox['tickers'])} papéis ({', '.join(sandbox['tickers'])}). Ela não é a base da pesquisa: para os dados do estudo, use as páginas acima."
    )
