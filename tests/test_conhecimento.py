"""The generated knowledge base: one dossier per company, every theme in the register, and a generator that refuses a missing source."""
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("gerar_conhecimento", "scripts/gerar_conhecimento.py")
gen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gen)
DOCS = Path("docs/conhecimento")
SUMMARY = json.loads(Path("versionado/conhecimento/resumo_registro.json").read_text("utf8"))


def test_every_company_has_a_dossier_and_the_index_lists_it():
    pages = sorted(p.stem for p in (DOCS / "empresas").glob("BR_CVM_*.md"))
    index = (DOCS / "empresas/LEIA_ME.md").read_text("utf8")
    assert len(pages) == SUMMARY["dossies"] and all(f"({p}.md)" in index for p in pages)


def test_the_register_has_every_theme_and_no_company_outside_the_universe():
    assert set(SUMMARY["por_tema"]) == set(gen.THEMES) and not SUMMARY["companhias_fora_do_universo"]
    assert sum(SUMMARY["por_tema"].values()) == SUMMARY["registro"]


def test_the_guides_quote_the_register():
    number = f"{SUMMARY['registro']:,}".replace(",", ".")
    assert number in (DOCS / "LEIA_ME.md").read_text("utf8") and number in (DOCS / "MANUAL_CVM.md").read_text("utf8")


def test_the_indicator_page_lists_the_catalog():
    from marketdata.fundamentals.derived import REGISTRY
    import marketdata.fundamentals.catalog  # noqa: F401

    page = (DOCS / "INDICADORES.md").read_text("utf8")
    assert all(f"`{name}`" in page for name, i in REGISTRY.items() if i.group)


def test_a_missing_source_stops_the_generator(monkeypatch, tmp_path):
    monkeypatch.setattr(gen, "SOURCES", [tmp_path / "nao_existe.csv"])
    with pytest.raises(SystemExit, match="fontes ausentes"):
        gen.main()


@pytest.mark.parametrize("variable,value,text", [("assets", 773000.0, "R$ 773 000"), ("assets", 2_500_000_000.0, "R$ 2 500,0 mi"), ("roa_ttm", 0.1234, "0,1234"), ("assets", None, "—")])
def test_money_carries_its_unit(variable, value, text):
    assert gen.show(variable, value) == text
