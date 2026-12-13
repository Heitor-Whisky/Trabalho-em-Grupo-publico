"""T9 da revisão geral: a planilha da entrega mostra a data e as contagens calculadas, sem texto de uma versão anterior."""
import re
from pathlib import Path

import polars as pl
import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "BASE_ESTUDO_MESTRADO_v17.xlsx"
BASE = ROOT / "versionado/exports/mestrado_didatico_v17_20261030"


@pytest.fixture(scope="module")
def cells():
    if not BOOK.exists():
        pytest.skip("planilha fora deste clone")
    book = load_workbook(BOOK, read_only=True)
    return {name: [str(v) for row in book[name].iter_rows(values_only=True) for v in row if v is not None] for name in ("Apresentação", "Números-chave", "Hipóteses", "Limitações")}


def test_the_presentation_names_the_version_and_the_date_of_the_estimation(cells):
    text = " ".join(cells["Apresentação"])
    assert "v17" in text and "30/10/2026" in text


def test_no_sheet_carries_the_date_of_an_earlier_delivery(cells):
    for name, values in cells.items():
        assert not [v for v in values if re.search(r"\b(?:28|29)/10/2026\b", v) and "v16" not in v and "v15" not in v], name


def test_the_counts_on_the_sheets_are_those_of_the_base(cells):
    rows = pl.scan_parquet(BASE / "base_principal.parquet").select(pl.len()).collect().item()
    text = " ".join(cells["Apresentação"] + cells["Números-chave"])
    assert f"{rows:,}".replace(",", ".") in text


def test_the_hypotheses_sheet_has_the_eight_tests(cells):
    assert {f"H{i}" for i in range(1, 9)} <= set(cells["Hipóteses"])
