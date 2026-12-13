"""v17, phase 7: panel_release.deliver and ResearchRun.execute end to end on minimal synthetic data, the generated CLI reference and the
checked replacements of scripts/nova_versao.py.

deliver: previous panel with company A, runs with A and the new company N. The data carries, on purpose, one document refiled late, one
restated prior year and one value known after the cutoff, the paths that rows without them would not reach."""
import importlib.util
import json
import zipfile
from pathlib import Path

import polars as pl
import pytest

from conftest import make_cotahist_line
from marketdata.services import panel_release as pr
from test_research_run import run_fixture

ROOT = Path(__file__).resolve().parents[1]
GROWTH = ["revenue", "ebit", "net_income_total", "cfo"]
VARIABLES = [f"{v}{suffix}" for v in GROWTH for suffix in ("_ttm", "_ttm_yoy", "_ttm_yoy_panel")] + ["net_income_total_quarter", "net_income_owners_quarter", "net_income_owners_ttm"]
PREVIOUS_KEYS = [("A", "2023-03-31"), ("A", "2023-12-31"), ("A", "2024-03-31")]
RUN_KEYS = PREVIOUS_KEYS + [("N", "2024-03-31")]
LATE, RESTATED_YEAR = ("A", "2024-03-31"), ("A", "2023-03-31")
LISTS = {name: pl.List(pl.String) for name in ("accepted_series_source_scopes", "component_documents", "yoy_basis_alert")}
CELLS = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "gap_state": pl.String, "primary_cause": pl.String,
         "primary_operand": pl.String, "route_class": pl.String}
GATE = {"failure": pl.String, "company_id": pl.String, "variable": pl.String, "cause": pl.String, "before": pl.Int64, "after": pl.Int64}


def document(company, date):
    return f"doc-{company}-{date}"


def observation(company, date):
    return dict(knowledge_date=f"{date[:4]}-05-10", observation_document=document(company, date), document_type="DFP" if date.endswith("12-31") else "ITR",
                filing_version=1, first_version_missing=False, comparability_policy="B", comparability_policy_version="1", comparability_policy_sha256="sha",
                scope_policy_version="1", scope_policy_sha256="sha", requested_consolidated=True, source_consolidated=True, scope_inherited=False, scope_reason="nenhum")


def value(variable, key, restated=False):
    if restated and key == LATE and variable == "revenue_ttm_yoy":
        return 0.25
    if restated and key == RESTATED_YEAR and variable == "cfo_ttm":
        return 110_000.0
    return 0.1 if "yoy" in variable else 100_000.0


def run_folder(folder, keys, *, restated=False, change=None):
    """analytical_wide and analytical_long of one run; ``change`` is a key whose revenue_ttm moves (a previous key changing without cause)."""
    folder.mkdir(parents=True)
    long, wide = [], []
    for key in keys:
        company, date = key
        numbers = {v: value(v, key, restated) + (1.0 if v == "revenue_ttm" and key == change else 0.0) for v in VARIABLES}
        wide.append(dict(company_id=company, reference_date=date, **numbers))
        for variable, number in numbers.items():
            flagged = key == LATE and variable == "revenue_ttm" and not restated
            long.append(dict(company_id=company, reference_date=date, variable=variable, value=number, same_day_multiple_documents=False, hypotheses_json="[]",
                             result_available_from="2024-08-01" if flagged else f"{date[:4]}-05-10", result_known_at_observation_cutoff=not flagged,
                             accepted_series_source_scopes=["False", "True"] if flagged else [], yoy_basis_alert=[],
                             component_documents=[document(company, date), document(company, "2023-03-31")] if key == LATE else [document(company, date)],
                             **observation(company, date)))
    pl.DataFrame(wide).write_parquet(folder / "analytical_wide.parquet")
    pl.DataFrame(long, schema_overrides=LISTS).write_parquet(folder / "analytical_long.parquet")
    (folder / "manifest.json").write_text("{}", encoding="utf8")
    (folder / "regeneration_manifest.json").write_text("{}", encoding="utf8")


def gap_folder(folder, keys):
    folder.mkdir(parents=True)
    cells = [dict(company_id=c, reference_date=d, variable=v, gap_state="internal" if (c, d, v) == ("A", "2023-12-31", "cfo_ttm") else "available",
                  primary_cause="unmapped" if (c, d, v) == ("A", "2023-12-31", "cfo_ttm") else None, primary_operand=None, route_class="reported")
             for c, d in keys for v in ("revenue_ttm", "cfo_ttm")]
    pl.DataFrame(cells, schema=CELLS).write_parquet(folder / "celulas.parquet")
    pl.DataFrame(dict(cause=["unmapped"], description=["sem causa mapeada"])).write_parquet(folder / "taxonomia.parquet")
    pl.DataFrame(schema=GATE).write_parquet(folder / "trava.parquet")


def previous_delivery(folder):
    folder.mkdir(parents=True)
    rows = [dict(company_id=c, reference_date=d, name=f"Companhia {c}", liquidity_95=True, same_day_multiple_documents_alert=False, **observation(c, d),
                 **{v: value(v, (c, d)) for v in VARIABLES}) for c, d in PREVIOUS_KEYS]
    pl.DataFrame(rows).write_parquet(folder / "painel_fundamentos.parquet")
    pl.DataFrame(dict(variable=["revenue_ttm"], scenario=["Base completa"], available=[3])).write_parquet(folder / "cobertura_variavel.parquet")
    pl.DataFrame(dict(variable=["revenue_ttm"], definition=["Receita em doze meses"])).write_parquet(folder / "dicionario.parquet")
    (folder / "orientacoes.json").write_text(json.dumps([{"assunto": "Retornos", "orientacao": "ler"}]), encoding="utf8")
    sheets = [{"name": "Painel", "columns": [{"field": "company_id"}]}, {"name": "Comparação"}, {"name": "Empresas"}, {"name": "PIT x reapresentado"}]
    (folder / "exportacao_documentada.json").write_text(json.dumps({"workbook": "antigo.xlsx", "sheets": sheets}), encoding="utf8")


def release(root, *, run_keys=RUN_KEYS, change=None, allowed=None):
    """Every input of panel_release.deliver under ``root``; returns the configuration path."""
    run_folder(root / "pit", run_keys, change=change)
    run_folder(root / "restated", run_keys, restated=True)
    run_folder(root / "icpc09", run_keys)
    gap_folder(root / "pit_gaps", run_keys)
    gap_folder(root / "restated_gaps", run_keys)
    previous_delivery(root / "anterior")
    documents = [dict(document_key=document(c, d), company_id=c, document_type=observation(c, d)["document_type"], reference_date=d,
                      filing_date="2024-06-01" if (c, d) == RESTATED_YEAR else f"{d[:4]}-05-10") for c, d in RUN_KEYS]  # the first ITR is filed after the next one
    pl.DataFrame(documents).write_parquet(root / "documents.parquet")
    pl.DataFrame(dict(company_id=["A", "N"], name=["Companhia A", "Companhia N"])).write_parquet(root / "selecao.parquet")
    pl.DataFrame(dict(company_id=["A", "N"], nova=[False, True])).write_parquet(root / "universo.parquet")
    config = dict(release="vnova", output="saida", previous_delivery="anterior", previous_gap_cells="pit_gaps/celulas.parquet", documents="documents.parquet",
                  selection="selecao.parquet", universe="universo.parquet", new_flag="nova", workbook="novo.xlsx", companies_sheet="empresas.parquet",
                  expected_previous=dict(rows=3, companies=1), allowed_changes=allowed or {},
                  runs=dict(pit="pit", restated="restated", pit_gaps="pit_gaps", restated_gaps="restated_gaps", icpc09="icpc09"),
                  labels=dict(previous="vant", current="vnova", new_group="novas", previous_group="anteriores", previous_text="anterior", current_text="nova"))
    path = root / "release.json"
    path.write_text(json.dumps(config), encoding="utf8")
    return path


def test_deliver_builds_the_panel_of_a_new_version(tmp_path):
    manifest = pr.deliver(release(tmp_path))
    out = tmp_path / "saida"
    assert (manifest["rows"], manifest["companies"], manifest["new_rows"], manifest["new_companies_with_rows"]) == (4, 2, 1, 1)
    assert manifest["unexpected_changes"] == [] and manifest["gate_failures"] == [] and manifest["late_refiled_documents"] == 1
    assert manifest["internal_gaps"] == {"vant": 1, "vnova": 1, "vnova_nova": 0, "vnova_unmapped": 1}
    assert json.loads((out / "manifest.json").read_text(encoding="utf8"))["release"] == "vnova"
    for name in ("painel_fundamentos", "painel_reapresentado", "mudancas_vs_vant", "comparacao_vant", "trava_vs_vant", "pit_vs_reapresentado", "dicionario"):
        assert (out / f"{name}.parquet").is_file(), name
    assert json.loads((out / "exportacao_documentada.json").read_text(encoding="utf8"))["workbook"] == "novo.xlsx"
    panel = pl.read_parquet(out / "painel_fundamentos.parquet")
    assert sorted(panel.select("company_id", "reference_date").rows()) == RUN_KEYS
    assert panel.filter(pl.col("company_id") == "N")["liquidity_95"].is_null().all()  # external columns of a new company wait for the formation
    assert panel.filter(pl.col("company_id") == "N")["name"].to_list() == ["Companhia N"]


def test_deliver_keeps_the_marks_of_late_values_refilings_and_restated_years(tmp_path):
    pr.deliver(release(tmp_path))
    panel = pl.read_parquet(tmp_path / "saida/painel_fundamentos.parquet")
    row = panel.filter((pl.col("company_id") == "A") & (pl.col("reference_date") == "2024-03-31")).row(0, named=True)
    assert row["has_values_known_after_cutoff"] and row["variables_known_later"] == ["revenue_ttm"] and row["has_mixed_scope_rolling_values"]
    # the restated growth reads a document refiled late, and differs: the single basis stays with the original value
    assert (row["revenue_ttm_yoy_restated"], row["revenue_ttm_yoy_single_basis"]) == (0.25, 0.1)
    assert row["revenue_ttm_yoy_single_basis__basis"] == "original_no_corte"
    assert row["revenue_ttm_yoy_single_basis__fallback_reason"] == "reapresentacao_tardia_do_documento"
    assert row["cfo_ttm_yoy_panel__prior_restated"] is True and row["cfo_ttm_yoy_panel__prior_restatement_pct"] == pytest.approx(0.1)
    assert row["ebit_ttm_yoy_panel__prior_restated"] is False
    gaps = panel.filter(pl.col("reference_date") == "2023-12-31").row(0, named=True)
    assert gaps["core_internal_gap_count"] == 1 and gaps["cfo_ttm__gap"] == "internal"


def test_deliver_stops_on_a_change_without_cause(tmp_path):
    with pytest.raises(ValueError, match="mudaram sem causa"):
        pr.deliver(release(tmp_path, change=("A", "2023-12-31")))
    changes = pl.read_parquet(tmp_path / "saida/mudancas_vs_vant.parquet")
    assert changes.to_dicts() == [dict(coluna="revenue_ttm", company_id="A", linhas=1, causa="INESPERADA")]


def test_deliver_accepts_a_change_with_a_documented_cause(tmp_path):
    manifest = pr.deliver(release(tmp_path, change=("A", "2023-12-31"), allowed={"A": "documentada"}))
    assert manifest["unexpected_changes"] == [] and manifest["previous_keys_changed"] == [dict(causa="documentada", linhas=1, companhias=1, colunas=1)]


def with_ticker(root, *, column=True, config=None):
    """The previous delivery of ``release`` with the panel's ``ticker`` column (null in one row, as in v17) and the Painel sheet citing it;
    ``config`` adds keys to the configuration."""
    folder = root / "anterior"
    if column:
        panel = pl.read_parquet(folder / "painel_fundamentos.parquet")
        panel.with_columns(pl.Series("ticker", ["AAA3", "AAA3", None], dtype=pl.String)).write_parquet(folder / "painel_fundamentos.parquet")
        export = json.loads((folder / "exportacao_documentada.json").read_text(encoding="utf8"))
        export["sheets"][0]["columns"].append({"field": "ticker"})
        (folder / "exportacao_documentada.json").write_text(json.dumps(export), encoding="utf8")
        dictionary = pl.read_parquet(folder / "dicionario.parquet")
        pl.concat([dictionary, pl.DataFrame(dict(variable=["ticker"], definition=["Ticker congelado"]))]).write_parquet(folder / "dicionario.parquet")
    path = root / "release.json"
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf8")) | (config or {})), encoding="utf8")
    return path


def delivered(out):
    """Every table, the guide, the export configuration and the manifest of a delivery, without the creation time, the configuration and the
    folders of the runs."""
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf8"))
    manifest = {k: v for k, v in manifest.items() if k not in ("created_at", "config", "runs")}
    tables = {p.name: pl.read_parquet(p) for p in sorted(out.glob("*.parquet"))}
    texts = {name: (out / name).read_text(encoding="utf8") for name in ("orientacoes.json", "exportacao_documentada.json")}
    return tables, texts, manifest


def test_deliver_with_an_empty_dropped_columns_is_the_delivery_of_today(tmp_path):
    """The v17 and the preserved deliveries: a previous panel with ``ticker`` and no dropped_columns (absent or empty) keep the column, and the
    delivery is the same either way."""
    outputs = []
    for case, config in [("ausente", None), ("vazia", {"dropped_columns": []})]:
        root = tmp_path / case
        root.mkdir()
        release(root)
        pr.deliver(with_ticker(root, config=config))
        outputs.append(delivered(root / "saida"))
    (tables, texts, manifest), (tables_empty, texts_empty, manifest_empty) = outputs
    assert tables.keys() == tables_empty.keys() and all(tables[k].equals(tables_empty[k]) for k in tables)
    assert texts == texts_empty and manifest == manifest_empty and "dropped_columns" not in manifest
    panel = tables["painel_fundamentos.parquet"]
    assert panel["ticker"].to_list()[:3] == ["AAA3", "AAA3", None] and panel.filter(pl.col("company_id") == "N")["ticker"].is_null().all()
    assert {"field": "ticker"} in json.loads(texts["exportacao_documentada.json"])["sheets"][0]["columns"]
    assert tables["dicionario.parquet"]["variable"].to_list() == ["revenue_ttm", "ticker"]  # the dictionary keeps describing the column it keeps


def test_deliver_drops_the_previous_ticker_without_an_unexpected_change(tmp_path):
    release(tmp_path)
    manifest = pr.deliver(with_ticker(tmp_path, config={"dropped_columns": ["ticker"]}))
    out = tmp_path / "saida"
    panel = pl.read_parquet(out / "painel_fundamentos.parquet")
    assert "ticker" not in panel.columns and sorted(panel.select("company_id", "reference_date").rows()) == RUN_KEYS
    assert manifest["unexpected_changes"] == [] and pl.read_parquet(out / "mudancas_vs_vant.parquet").height == 0
    assert manifest["dropped_columns"] == {"colunas": ["ticker"], "retiradas_do_anterior": ["ticker"], "ausentes_do_anterior": [], "retiradas_do_dicionario": ["ticker"]}
    assert pl.read_parquet(out / "dicionario.parquet")["variable"].to_list() == ["revenue_ttm"]
    painel = next(s for s in json.loads((out / "exportacao_documentada.json").read_text(encoding="utf8"))["sheets"] if s["name"] == "Painel")
    assert painel["columns"] == [{"field": "company_id"}]
    # Apart from the column, the delivery is the one of a previous panel that never had it.
    plain = tmp_path / "sem_coluna"
    plain.mkdir()
    release(plain)
    pr.deliver(plain / "release.json")
    tables, texts, rest = delivered(out)
    tables_plain, texts_plain, rest_plain = delivered(plain / "saida")
    assert all(tables[k].equals(tables_plain[k]) for k in tables_plain) and texts == texts_plain
    ignore = ("dropped_columns", "inputs", "files")  # the previous panel file differs
    assert {k: v for k, v in rest.items() if k not in ignore} == {k: v for k, v in rest_plain.items() if k not in ignore}


def test_deliver_tolerates_a_dropped_column_the_previous_panel_lacks_and_refuses_to_drop_a_key(tmp_path):
    release(tmp_path)
    manifest = pr.deliver(with_ticker(tmp_path, column=False, config={"dropped_columns": ["ticker"]}))
    assert manifest["dropped_columns"] == {"colunas": ["ticker"], "retiradas_do_anterior": [], "ausentes_do_anterior": ["ticker"], "retiradas_do_dicionario": []}
    assert "ticker" not in pl.read_parquet(tmp_path / "saida/painel_fundamentos.parquet").columns
    with pytest.raises(ValueError, match="não pode retirar chave"):
        pr.deliver(with_ticker(tmp_path, column=False, config={"dropped_columns": ["reference_date"]}))


def test_deliver_stops_when_the_run_loses_a_previous_key(tmp_path):
    with pytest.raises(ValueError, match="chaves anteriores ausentes"):
        pr.deliver(release(tmp_path, run_keys=[k for k in RUN_KEYS if k != ("A", "2023-12-31")]))


def quotes_archive(md):
    raw = md.config.storage.raw_dir / "b3/cotahist/COTAHIST_A2023.ZIP"
    raw.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(raw, "w") as z:
        z.writestr("data.TXT", make_cotahist_line())


PILOT = {"cases": [{"company_ids": ["external-A"], "years": [2023]}]}


def test_execute_runs_the_pilot_and_then_the_full_stage(md, tmp_path):
    quotes_archive(md)
    run = run_fixture(md, tmp_path)
    summary = run.execute(PILOT, download=False)
    assert summary["stage"] == "full" and summary["price_rows"] == 1 and summary["failed_partitions"] == []
    assert run.manifest["pilot_gate"]["passed"] and run.manifest["partitions"]["full:b3_2023"]["status"] == "complete"
    assert run.manifest["delivery_status"] == "partial_sources_or_processing"  # the two CVM archives of 2023 are not available
    validation = json.loads((run.output / "pilot_validation.json").read_text(encoding="utf8"))
    assert validation["application_gate_passed"] and validation["cases"][0]["quotes"][0]["rows"] == 1
    assert (run.output / "pilot/summary.json").is_file() and (run.output / "full/summary.json").is_file()


def test_execute_does_not_start_the_full_stage_after_a_failed_pilot(md, tmp_path, monkeypatch):
    quotes_archive(md)
    run = run_fixture(md, tmp_path)

    def failure(*args):
        raise ValueError("falha sintética")

    monkeypatch.setattr(run, "_prices", failure)
    with pytest.raises(ValueError, match="Pilot systemic failure"):
        run.execute(PILOT, download=False)
    assert run.manifest["partitions"]["pilot:b3_2023"]["status"] == "failed" and not run.manifest["pilot_gate"]["passed"]
    assert not any(key.startswith("full:") for key in run.manifest["partitions"])


def script(name):
    spec = importlib.util.spec_from_file_location(f"{name}_teste", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_cli_reference_is_what_the_code_generates():
    reference = script("gerar_referencia_cli")
    text = reference.render(reference.CLI.read_text(encoding="utf8"))
    assert text == reference.TARGET.read_text(encoding="utf8"), "rode python scripts/gerar_referencia_cli.py"
    for command in ("estimate", "formation", "release-panel", "quality-gate", "reintegrate", "regenerate-derived", "prepare-estimation"):
        assert f"### `{command}`" in text and command in reference.NOTES


def test_new_version_replaces_the_current_version_and_then_the_previous(tmp_path):
    version = script("nova_versao")
    for name in ("v16_2_20261030", "formacao_v16_2_20261030", "v16_1_20261029", "formacao_v16_1_20261029"):
        (tmp_path / "versionado/audits" / name).mkdir(parents=True)
    rules = version.rules("v16_1", "v16_2", "v17", "20261101", tmp_path)
    source = ("versionado/audits/v16_2_20261030/x_v16_2.py formacao_v16_1_20261029 V162 D161 v16.2 didactic-panel-16.2 v16_1 "
              "v16_20261028 auditoria_independente_v16_2_20261030")
    text, counts = version.substitute(source, rules)
    assert text == ("versionado/audits/v17_20261101/x_v17.py formacao_v16_2_20261030 V17 D162 v17 didactic-panel-17 v16_2 "
                    "v16_20261028 auditoria_independente_v16_2_20261030")  # inputs kept from v16 and the audit of v16.2 stay
    assert sum(counts.values()) == 8


def test_new_version_stops_on_a_replacement_that_does_not_add_up():
    version = script("nova_versao")
    with pytest.raises(AssertionError):
        version.substitute("a", [("a", "aa")])  # the old term is still in the text


def test_new_version_refuses_a_stage_without_a_folder_in_the_current_version(tmp_path):
    version = script("nova_versao")
    for name in ("v16_2_20261030", "v16_1_20261029", "formacao_v16_1_20261029"):
        (tmp_path / "versionado/audits" / name).mkdir(parents=True)
    with pytest.raises(AssertionError, match="sem pasta"):
        version.rules("v16_1", "v16_2", "v17", "20261101", tmp_path)
