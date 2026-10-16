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
    "page", sorted((ROOT / "ui/pages").glob("*.py")), ids=lambda p: p.stem
)
def test_pages_render(page, ui_environment):
    app = AppTest.from_file(str(page)).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]


def test_export_prices_and_persist_download(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/pages/5_exportacao.py")).run(timeout=30)
    app.selectbox(key="export_kind").select("Cotações").run(timeout=30)
    app.button(key="generate_export").click().run(timeout=30)
    assert not app.exception
    assert app.session_state["export_result"]["counts"] == {"Cotacoes": 1}
    payload = app.session_state["export_result"]["payload"]
    app.run(timeout=30)
    assert app.session_state["export_result"]["payload"] == payload
    assert app.get("download_button")


def test_price_chart_hide_volume(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/pages/4_cotacoes.py")).run(timeout=30)
    next(c for c in app.checkbox if c.label == "Volume").uncheck().run(timeout=30)
    assert not app.exception


def test_export_filters_follow_content(ui_environment):
    app = AppTest.from_file(str(ROOT / "ui/pages/5_exportacao.py")).run(timeout=30)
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
    app = AppTest.from_file(str(ROOT / "ui/pages/7_referencia.py")).run(timeout=30)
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
    app=AppTest.from_file(str(ROOT/'ui/pages/5_exportacao.py')).run(timeout=30)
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
