"""O dicionário da Base 4.0: toda coluna que as regras criam tem entrada, e todo texto trocado aponta para variável que existe."""

import json
from pathlib import Path

import polars as pl

from marketdata.live import rules

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "versionado/live/regras_release"
TEXTS = json.loads((ROOT / "versionado/live/dicionario_base/textos_base_4_0.json").read_text(encoding="utf-8"))
PANEL_V17 = pl.read_parquet(ROOT / "versionado/exports/v17_20261030/dicionario.parquet")
BASE_V17 = pl.read_parquet(ROOT / "versionado/exports/mestrado_didatico_v17_20261030/dicionario.parquet")
NEW_PANEL_COLUMNS = {
    "risco_sacado_20261223.json": {"supplier_finance_short", "supplier_finance_long"},
    "juiz_ebitda_divulgado_20261208.json": {"ebitda_ttm__source", "ebitda_estimated_ttm__source"},
    "capex_obra_concessao_20261209b.json": {"capex_ttm__concession_works", "capex_quarter__concession_works"},
}


def test_the_columns_created_by_the_rules_of_rodada6_bring_their_dictionary(tmp_path):
    for name, columns in NEW_PANEL_COLUMNS.items():
        rule = json.loads((RULES / name).read_text(encoding="utf-8"))
        rows = pl.read_csv(ROOT / rule["dicionario"], infer_schema_length=0)
        assert rows.columns == PANEL_V17.columns, name
        assert set(rows["variable"]) == columns, name
        assert not columns & set(PANEL_V17["variable"]), name
        assert rows["definition"].null_count() == 0 and rows["label"].null_count() == 0, name
    loaded = rules.load([RULES / name for name in NEW_PANEL_COLUMNS], ROOT)
    joined = pl.read_csv(rules.dictionary_supplement(loaded, ROOT, tmp_path / "junto.csv"), infer_schema_length=0)
    assert set(joined["variable"]) == set().union(*NEW_PANEL_COLUMNS.values()) and joined["variable"].is_unique().all()


def test_the_texts_of_base_4_0_replace_only_variables_that_exist():
    base, panel = set(BASE_V17["variable"]), set(PANEL_V17["variable"])
    assert set(TEXTS["base"]["substitui"]) | set(TEXTS["base"]["retira"]) <= base
    assert not set(TEXTS["base"]["acrescenta"]) & base
    assert set(TEXTS["painel"]["substitui"]) <= panel
    for fields in TEXTS["base"]["substitui"].values():
        assert fields and set(fields) <= {"definition", "formula", "unit", "limitation"}
    for fields in TEXTS["base"]["acrescenta"].values():
        assert fields["definition"]
    for fields in TEXTS["painel"]["substitui"].values():
        assert fields and set(fields) <= set(PANEL_V17.columns) - {"variable"}
