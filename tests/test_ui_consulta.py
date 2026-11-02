"""The Consultar pages and the workbooks, on the real v17 release: they read through Fundamentals, so a page must answer, refuse in words or say the release is missing, and never show a traceback."""
import datetime
import io
import shutil
import subprocess
from pathlib import Path

import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.release import ANCHOR, ANCHORS
from marketdata.fundamentals.workbook import company_workbook, screen_workbook

ROOT = Path(__file__).resolve().parents[1]
SOFFICE = shutil.which("soffice") or (r"C:/Program Files/LibreOffice/program/soffice.exe" if Path(r"C:/Program Files/LibreOffice/program/soffice.exe").exists() else None)
REQUIRED = [ROOT / path for path in ANCHORS[ANCHOR].values()]
needs_release = pytest.mark.skipif(not all(p.exists() for p in REQUIRED), reason="o release v17 não está completo nesta instalação")  # o CI tem só parte dos arquivos


def page(name):
    return AppTest.from_file(str(ROOT / "ui/app_pages" / name), default_timeout=90)


@needs_release
def test_the_company_page_opens_a_company():
    app = page("14_ficha.py").run()
    app.text_input(key="ficha_empresa").set_value("WEGE3").run()
    assert not app.exception and "WEG" in app.subheader[0].value.upper() and len(app.metric) == 5


@needs_release
@pytest.mark.parametrize("text", ["RUMO3", "nao existe empresa"])
def test_an_ambiguous_or_unknown_company_is_an_answer(text):
    app = page("14_ficha.py").run()
    app.text_input(key="ficha_empresa").set_value(text).run()
    assert not app.exception and app.warning


@needs_release
def test_the_company_page_at_a_past_date_stops_at_that_date():
    app = page("14_ficha.py").run()
    app.text_input(key="ficha_empresa").set_value("AMER3").run()
    app.date_input(key="ficha_data").set_value(datetime.date(2015, 6, 30)).run()
    assert not app.exception and "BTOW3" in " ".join(c.value for c in app.caption)


@needs_release
def test_the_screen_answers_and_refuses_a_bad_ratio():
    app = page("15_triagem.py").run()
    assert not app.exception and app.dataframe
    app.text_input(key="triagem_razao").set_value("ebit_ttm / return_yahoo_adj_12m")
    app.button[0].click().run()
    assert not app.exception and app.warning


@needs_release
def test_the_screen_shows_multiples():
    app = page("15_triagem.py").run()
    app.segmented_control(key="triagem_modo").set_value("Múltiplos").run()
    assert not app.exception and app.dataframe


def test_a_page_without_the_release_says_so(monkeypatch):
    from marketdata.fundamentals import release

    monkeypatch.setenv("MARKETDATA_ROOT", str(ROOT / "nao_existe"))
    assert release.project_root() == ROOT / "nao_existe"
    app = page("14_ficha.py").run()
    assert not app.exception


def test_a_file_missing_from_the_release_is_a_message_not_a_traceback(monkeypatch):
    from marketdata.fundamentals import ReleaseError
    from ui.utils import leitura

    shown = []
    monkeypatch.setattr(leitura.st, "warning", lambda text, **kwargs: shown.append(text))

    def fails():
        raise ReleaseError("release v17: arquivo ausente: x.parquet")

    assert leitura.guarded(fails) is None and "x.parquet" in shown[0]


def test_old_fundamentals_pages_leave_the_menu_only_with_the_catalog():
    from ui import navigation

    legacy = {p.title for p in navigation.PAGES if p.legacy}
    assert legacy == {"Painel da geração local", "Empresa", "Demonstrações contábeis"}
    assert navigation.GROUP_ORDER[True][1] == navigation.CONSULT


@needs_release
def test_a_company_workbook_has_live_ratios_and_stops_at_the_date():
    f = Fundamentals()
    book = load_workbook(io.BytesIO(company_workbook(f, "WEGE3", "2020-06-30")))
    series = book["Série"]
    assert [s for s in book.sheetnames] == ["Ficha", "Série", "Origem", "Como ler"]
    assert str(series.cell(2, 14).value).startswith("=IF(") and series.cell(series.max_row, 1).value <= "2020-03-31"


@needs_release
@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado")
def test_formulas_recalculate_to_the_catalog_without_errors(tmp_path):
    f = Fundamentals()
    source = tmp_path / "ficha.xlsx"
    source.write_bytes(company_workbook(f, "WEGE3"))
    frame = f.cross_section(["revenue_ttm", "roe_total_ttm"], reference="2024-12-31").data.head(20).select("company_id", "revenue_ttm", "roe_total_ttm")
    cut = tmp_path / "corte.xlsx"
    cut.write_bytes(screen_workbook(frame, "teste", "v17"))
    out = tmp_path / "saida"
    subprocess.run([SOFFICE, "--headless", f"-env:UserInstallation=file:///{(tmp_path / 'perfil').as_posix()}", "--convert-to", "xlsx", "--outdir", str(out), str(source), str(cut)], check=True, capture_output=True, timeout=120)
    values = load_workbook(out / "ficha.xlsx", data_only=True)["Série"]
    header = [c.value for c in values[1]]
    rows = {values.cell(r, 1).value: r for r in range(2, values.max_row + 1)}
    row = rows["2024-12-31"]
    for label, name in (("Margem EBIT", "ebit_margin_ttm"), ("ROE", "roe_total_ttm"), ("ROA", "roa_ttm")):
        assert values.cell(row, header.index(label) + 1).value == pytest.approx(f.value("WEGE3", name, reference="2024-12-31").value)
    assert not [c.value for line in values.iter_rows() for c in line if isinstance(c.value, str) and c.value.startswith("#")]
    corte = load_workbook(out / "corte.xlsx", data_only=True)["Corte"]
    assert corte.cell(2, 2).value == pytest.approx(frame["revenue_ttm"].median())


@needs_release
def test_both_pages_start_on_the_anchor():
    for name in ("14_ficha.py", "15_triagem.py"):
        app = page(name).run()
        assert not app.exception and app.selectbox(key="release_escolhido").value == ANCHOR
