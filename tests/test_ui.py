"""UI smoke and interaction tests against isolated, deterministic local fixtures."""

from pathlib import Path
import pytest
import yaml
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def ui_environment(populated_env, monkeypatch):
    path = populated_env.storage.base_dir.parent / "config.yaml"
    path.write_text(
        yaml.safe_dump(populated_env.model_dump(mode="json")), encoding="utf-8"
    )
    monkeypatch.setenv("MARKETDATA_CONFIG", str(path))
    # research pages read ENTREGA_FINAL/catalogo.json; the smoke tests stay hermetic with an absent catalog
    monkeypatch.setenv("MARKETDATA_CATALOG", str(populated_env.storage.base_dir.parent / "sem_catalogo.json"))
    return populated_env


@pytest.mark.parametrize(
    "page", sorted((ROOT / "ui/app_pages").glob("*.py")), ids=lambda p: p.stem
)
def test_pages_render(page, ui_environment):
    app = AppTest.from_file(str(page)).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]


def test_export_prices_and_persist_download(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/app_pages/5_exportacao.py")).run(timeout=30)
    app.selectbox(key="export_kind").select("Cotações").run(timeout=30)
    app.button(key="generate_export").click().run(timeout=30)
    assert not app.exception
    assert app.session_state["export_result"]["counts"] == {"Cotacoes": 1}
    payload = app.session_state["export_result"]["payload"]
    app.run(timeout=30)
    assert app.session_state["export_result"]["payload"] == payload
    assert app.get("download_button")


def test_price_chart_hide_volume(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/app_pages/4_cotacoes.py")).run(timeout=30)
    next(c for c in app.checkbox if c.label == "Volume").uncheck().run(timeout=30)
    assert not app.exception


def test_export_filters_follow_content(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/app_pages/5_exportacao.py")).run(timeout=30)
    assert any(s.label == "Regime contábil" for s in app.selectbox)
    app.selectbox(key="export_kind").select("Cotações").run(timeout=30)
    assert not any(s.label == "Regime contábil" for s in app.selectbox)
    assert not app.multiselect
    assert any(s.label == "Tratamento dos preços" for s in app.selectbox)
    app.selectbox(key="export_kind").select("Fundamentos").run(timeout=30)
    assert not any(s.label == "Tratamento dos preços" for s in app.selectbox)


def test_reference_preview_export_and_stale_download(ui_environment, tmp_path):
    from test_reference_service import workbook
    path = workbook(tmp_path)
    app = AppTest.from_file(str(ROOT / "ui/app_pages/7_referencia.py")).run(timeout=30)
    app.text_input(key="reference_path").set_value(str(path)).run(timeout=30)
    next(b for b in app.button if b.label == "Importar e executar dry run").click().run(timeout=30)
    assert not app.exception
    assert app.session_state["reference_preview"][2]["companies_resolved"] == 1
    next(b for b in app.button if b.label == "Exportar dados locais da referência").click().run(timeout=30)
    assert not app.exception
    assert app.session_state["reference_export"][3]["Demonstracoes"] > 0
    assert app.get("download_button")
    next(s for s in app.selectbox if s.label == "Versões das demonstrações").select("latest").run(timeout=30)
    assert not app.get("download_button")


def test_analytical_export_preserves_restrictions_and_invalidates_download(ui_environment,tmp_path):
    import polars as pl
    path=tmp_path/'analytics.parquet'
    pl.DataFrame(dict(company_id=['C'],reference_date=['2023-12-31'],variable=['roic'],value=[None],
        status=['unavailable_disclosure'],reasons=[['operating_tax_not_disclosed']])).write_parquet(path)
    app=AppTest.from_file(str(ROOT/'ui/app_pages/5_exportacao.py')).run(timeout=30)
    app.selectbox(key='export_kind').select('Pesquisa: indicadores e componentes').run(timeout=30)
    app.text_input(key='analytical_path').set_value(str(path)).run(timeout=30)
    app.selectbox(key='analytical_format').select('csv').run(timeout=30)
    app.button(key='analytical_generate').click().run(timeout=30)
    assert not app.exception and not app.error
    assert app.session_state['analytical_result'][2]==1
    assert b'operating_tax_not_disclosed' in app.session_state['analytical_result'][3]
    assert app.get('download_button')
    app.text_input(key='analytical_start').set_value('2024-01-01').run(timeout=30)
    assert not app.get('download_button')


def _catalog_mode(monkeypatch, tmp_path, has_catalog):
    if has_catalog:
        catalog = tmp_path / "catalogo.json"
        catalog.write_text('{"status": "teste"}', encoding="utf-8")
        monkeypatch.setenv("MARKETDATA_CATALOG", str(catalog))


@pytest.mark.parametrize("has_catalog", [True, False], ids=["com_catalogo", "sem_catalogo"])
def test_navigation_registers_every_page(ui_environment, monkeypatch, tmp_path, has_catalog):
    from ui.navigation import PAGES
    _catalog_mode(monkeypatch, tmp_path, has_catalog)
    registered = {p.file for p in PAGES}
    assert registered == {f"app_pages/{p.name}" for p in (ROOT / "ui/app_pages").glob("*.py")}
    at = AppTest.from_file(str(ROOT / "ui/app.py")).run(timeout=30)
    assert not at.exception, [e.message for e in at.exception]
    for page in sorted(registered):
        at.switch_page(page).run(timeout=30)
        assert not at.exception, (page, [e.message for e in at.exception])


def test_navigation_without_catalog_puts_extractor_first(ui_environment):
    from ui import navigation
    groups = list(navigation.GROUP_ORDER[False])
    assert groups.index(navigation.EXTRACTOR) < groups.index(navigation.RESEARCH)
    at = AppTest.from_file(str(ROOT / "ui/app.py")).run(timeout=30)
    assert not at.exception, [e.message for e in at.exception]
    assert at.title[0].value == "Extrator de dados CVM e B3"
    assert any("Extrair e exportar" in link.value for link in at.page_link)


def test_gui_command_runs_from_project_root(monkeypatch):
    import subprocess
    import sys
    from marketdata import cli
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw)))
    monkeypatch.setattr(sys, "argv", ["marketdata", "gui", "--headless"])
    cli.main()
    cmd, kw = calls[0]
    assert Path(kw["cwd"]).resolve() == ROOT
    assert "--server.address=127.0.0.1" in cmd and "--browser.gatherUsageStats=false" in cmd and "--server.headless=true" in cmd


def test_no_deprecated_width_flags_nor_embedded_html():
    """Appearance comes from .streamlit/config.toml: no use_container_width, no raw HTML/CSS and no emoji icons in the UI code."""
    import re
    emoji = re.compile("[🌀-🫿☀-➿]")
    # a ui/pages folder next to app.py turns on Streamlit's old page discovery: a fresh session opened on a page URL (or F5)
    # would run that page alone, without app.py, its navigation and its layout
    assert not (ROOT / "ui" / "pages").exists()
    for path in (ROOT / "ui").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "use_container_width" not in text, path
        assert "unsafe_allow_html" not in text and "<style" not in text, path
        assert not emoji.search(text), (path, emoji.findall(text))


def test_page_titles_match_navigation(ui_environment):
    from ui import navigation
    for spec in navigation.PAGES:
        if spec.group in (navigation.HOME, navigation.RESEARCH):
            continue  # with the research catalog: tests/test_ui_delivery.py::test_navigation_titles_match_pages
        app = AppTest.from_file(str(ROOT / "ui" / spec.file)).run(timeout=30)
        assert not app.exception, (spec.file, [e.message for e in app.exception])
        assert app.title[0].value == spec.title, spec.file


def test_extractor_page_keeps_sources_offline_default_and_three_export_formats(tmp_path):
    """The generic extractor (docs/EXTRACTOR_GUIDE.md › Interface): CVM, B3 and Yahoo filters, local files only by default,
    a filter change invalidates the export, and the ZIP is offered in Parquet, CSV and Excel."""
    import io
    import zipfile
    from tests.test_extraction_service import cvm_archive
    cvm_archive(tmp_path)
    at = AppTest.from_file(str(ROOT / "ui/app_pages/0_extrair.py"), default_timeout=60).run()
    assert at.checkbox(key="extract_offline").value is True
    at.text_input(key="extract_ids_cvm").set_value("123")
    at.date_input(key="extract_start").set_value(__import__("datetime").date(2023, 1, 1))
    at.text_input(key="extract_workspace").set_value(str(tmp_path / "workspace"))
    at.text_area(key="extract_raw").set_value(str(tmp_path)).run()
    at.button[0].click().run()
    assert not at.exception, [e.message for e in at.exception]
    for fmt in ("parquet", "csv", "xlsx"):
        at.segmented_control(key="extract_format").set_value(fmt).run()
        assert not at.exception and len(at.get("download_button")) == 1, fmt
    bundle = at.session_state["extract_result"][1]
    with zipfile.ZipFile(io.BytesIO(bundle.export_bytes("csv"))) as z:
        assert "manifest.json" in z.namelist()
    at.text_input(key="extract_ids_cvm").set_value("456").run()
    assert not at.get("download_button")
    at.radio(key="extract_product").set_value("Cotações").run()
    for source in ("B3", "Yahoo"):
        at.selectbox(key="extract_source").set_value(source).run()
        assert not at.exception, source
        assert at.checkbox(key="extract_offline").value is True
    assert any(t.label.startswith("Símbolos Yahoo") for t in at.text_input)


def test_app_runs_without_the_streamlit_server():
    """After an AppTest of ui/app.py, multiprocessing (spawn) re-runs it as __mp_main__ in each worker, without a server:
    it must not raise there, or the process pools of later tests break (BrokenProcessPool)."""
    import runpy
    runpy.run_path(str(ROOT / "ui/app.py"), run_name="__mp_main__")


def test_folder_picker_lists_snapshot_folders(tmp_path, monkeypatch):
    """Snapshot local and Liquidez e eventos list the folders that contain the marker file (parent=True, kind='dir')."""
    run = tmp_path / "data/extractions/snapshots/q1/r1"
    run.mkdir(parents=True)
    (run / "manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("MARKETDATA_PROJECT_ROOT", str(tmp_path))
    script = ("from ui.components.pickers import path_picker\n"
              "path_picker('Snapshot', ['data/extractions/snapshots/*/*/manifest.json'], key='p', text_key='t', kind='dir', parent=True)")
    at = AppTest.from_string(script).run(timeout=30)
    assert not at.exception, [e.message for e in at.exception]
    assert at.selectbox(key="p").options == ["data/extractions/snapshots/q1/r1"]
    at.text_input(key="t").set_value("outro").run(timeout=30)
    assert not at.exception
