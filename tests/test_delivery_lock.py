"""Master lock of the deliveries, on small synthetic deliveries: each weakness T1 to T6 and T10 has a case that fails."""
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.validation import delivery_lock
from marketdata.validation.delivery_lock import FAIL, OK, WAIVED, LockError, main, require, run

BASE = "base_principal.parquet"
LIMITS = "limites_winsorizacao.parquet"
SCOPE, POPULATION = "cross-section", "formation_eligible"
D1, D2 = "2020-03-31", "2020-06-30"


def _base() -> pl.DataFrame:
    return pl.DataFrame({
        "company_id": ["A", "A", "B", "B", "C"],
        "formation_date": [D1, D2, D1, D2, D2],
        "reference_date": ["2019-12-31", "2020-03-31", "2019-12-31", "2020-03-31", "2020-03-31"],
        "roa_pct": [1.0, 2.0, -50.0, 3.0, 90.0],
        "roa_pct_admissible": [True, True, True, True, False],
        "roa_pct_winsor": [1.0, 2.0, -10.0, 3.0, None],
        "assets": [100.0, 110.0, 50.0, 55.0, 70.0],
        "tags": [["x"], ["x", "y"], [], ["z"], None],
        "name": ["a", "a", "b", "b", "c"],
        "complete_ampliado": [True, True, True, False, False],
        "company_rows_main": [2, 2, 2, 2, 1],
        "company_rows_common": [2, 2, 1, 1, 0],
        "prior_eligible_formations": [0, 1, 0, 1, 0],
    }).with_columns(pl.col("formation_date").str.to_datetime().alias("signal_date"), pl.col("formation_date").str.to_datetime().dt.cast_time_unit("ms"))


def _limits() -> pl.DataFrame:
    return pl.DataFrame({"variable": ["roa_pct", "roa_pct"], "signal_date": [D1, D2], "lower": [-10.0, 0.0], "upper": [10.0, 10.0], "n": [2, 3],
                         "changed": [1, 0], "scope": [SCOPE, SCOPE], "population": [POPULATION, POPULATION], "n_sample": [None, None]},
                        schema_overrides={"n_sample": pl.Float64})


def _dictionary() -> pl.DataFrame:
    return pl.DataFrame({"variable": ["roa_pct", "assets"], "definition": ["ROA", "Ativo"], "unit": ["pp", "BRL"]})


def _scenarios() -> pl.DataFrame:
    return pl.DataFrame({"scenario": ["main", "sem_x"], "observations": [100, 90], "companies": [10, 9]})


def _state() -> pl.DataFrame:
    return pl.DataFrame({"company_id": ["A", "A", "B", "B", "C"], "formation_date": [D1, D2, D1, D2, D2], "formation_eligible": [True] * 5})


class Delivery:
    """Two folders and a configuration; a test changes one table of B and runs the lock."""

    def __init__(self, root: Path):
        self.root = root
        self.a, self.b, self.audit = root / "entrega_a", root / "entrega_b", root / "auditoria"
        for side in (self.a, self.b):
            side.mkdir()
            _base().write_parquet(side / BASE)
            _limits().write_parquet(side / LIMITS)
            _dictionary().write_parquet(side / "dicionario.parquet")
            _scenarios().write_parquet(side / "sensibilidade.parquet")
            _state().write_parquet(side / "estado_empresa_data.parquet")
        self.audit.mkdir()
        self.config = {
            "labels": {"a": "v1.1", "b": "v1.2"}, "a": "entrega_a", "b": "entrega_b", "output": "saida",
            "table": {"file": BASE, "key": ["company_id", "formation_date"]},
            "declared_columns": {"added": [], "removed": [], "type_changes": {}},
            "column_map": {"roa_pct": ["roa_ttm"], "roa_pct_admissible": ["roa_ttm"], "assets": ["assets"], "tags": ["tags"], "name": ["name"]},
            "causes": [], "row_causes": [],
            "winsorization": {"suffixes": {"_winsor": LIMITS}, "date_column": "signal_date", "source_date_column": "formation_date", "max_relative_change": 0.5},
            "history": {"group": "company_id", "columns": {
                "company_rows_main": {"count": "rows"}, "company_rows_common": {"count": "rows", "where": "complete_ampliado"},
                "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date", "where": "formation_eligible"}}},
            "dictionary": {"file": "dicionario.parquet", "altered": [], "added": [], "removed": []},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": {"observations": 5, "companies": 1}, "added": [], "removed": []}}

    def change(self, table: str, *exprs, frame=None):
        path = self.b / table
        (frame if frame is not None else pl.read_parquet(path).with_columns(*exprs)).write_parquet(path)

    def cell(self, column: str, value, company="A", date=D2):
        at = (pl.col("company_id") == company) & (pl.col("formation_date").cast(pl.String).str.slice(0, 10) == date)
        self.change(BASE, pl.when(at).then(pl.lit(value)).otherwise(pl.col(column)).cast(pl.read_parquet_schema(self.b / BASE)[column]).alias(column))

    def source(self, name: str, rows: list) -> str:
        pl.DataFrame(rows).write_csv(self.audit / name)
        return f"auditoria/{name}"

    def cause(self, name="contabil", rows=None, max_relative=0.5, **extra):
        """A cause reading (key, variable) cells of a long file."""
        rows = rows or [{"company_id": "A", "formation_date": D2, "variable": "roa_ttm"}]
        path = self.source(f"{name}.csv", rows)
        self.config["causes"].append({"name": name, "source": {"kind": "long", "path": path, "key": ["company_id", "formation_date"], "column_field": "variable"},
                                      "max_relative_change": max_relative, **extra})

    def run(self) -> dict:
        path = self.root / "config.json"
        path.write_text(json.dumps(self.config), "utf8")
        return run(path)

    def main(self) -> int:
        path = self.root / "config.json"
        path.write_text(json.dumps(self.config), "utf8")
        return main([str(path)])


def check(result: dict, code: str) -> dict:
    return next(c for c in result["checagens"] if c["checagem"] == code)


def cells(root: Path) -> pl.DataFrame:
    return pl.read_csv(root / "saida" / "trava_mestra_celulas.csv", infer_schema_length=0)


@pytest.fixture
def d(tmp_path) -> Delivery:
    return Delivery(tmp_path)


def test_identical_deliveries_have_no_cell_and_every_check_passes(d):
    result = d.run()
    assert result["tudo_ok"] and check(result, "celulas")["total"] == 0
    assert all(c["situacao"] == OK for c in result["checagens"])
    assert d.main() == 0


def test_null_test_on_the_same_folder_needs_the_declaration(d):
    d.config["b"] = "entrega_a"
    with pytest.raises(LockError, match="null_test"):
        d.run()
    d.config["null_test"] = True
    assert d.run()["tudo_ok"]


# T1: no guard is swallowed and no earlier output is ever read


@pytest.mark.parametrize("break_it", [lambda d: (d.b / LIMITS).unlink(), lambda d: (d.b / BASE).unlink(), lambda d: d.config.update(table={"file": BASE, "key": ["company_id"]})])
def test_t1_a_guard_aborts_and_leaves_no_old_result(d, break_it):
    saida = d.root / "saida"
    saida.mkdir()
    stale = saida / "trava_mestra.json"
    stale.write_text(json.dumps({"tudo_ok": True, "execucao": "antiga"}), "utf8")
    break_it(d)
    with pytest.raises(LockError):
        d.run()
    assert not stale.exists()


def test_t1_new_execution_id_each_run_and_in_every_output(d):
    first, second = d.run(), d.run()
    assert first["execucao"] != second["execucao"]
    assert json.loads((d.root / "saida/trava_mestra.json").read_text("utf8"))["execucao"] == second["execucao"]
    d.cell("assets", 111.0)
    d.run()
    written = cells(d.root)
    assert written.height == 1 and written["execucao"].n_unique() == 1


def test_t1_output_that_cannot_be_written_fails(d):
    (d.root / "saida").write_text("um arquivo no lugar da pasta", "utf8")
    with pytest.raises(OSError):
        d.run()


def test_t1_output_replaced_by_nothing_fails(d, monkeypatch):
    monkeypatch.setattr(delivery_lock.os, "replace", lambda *_: None)
    with pytest.raises(OSError):
        d.run()


def test_t1_output_inside_a_delivery_is_refused(d):
    d.config["output"] = "entrega_b/saida"
    with pytest.raises(LockError, match="dentro de uma entrega"):
        d.run()


def test_t1_no_except_systemexit_in_the_module():
    assert "SystemExit" not in Path(delivery_lock.__file__).read_text("utf8")


def test_t1_failing_lock_returns_one_and_require_raises(d):
    d.cell("assets", 111.0)
    assert d.main() == 1
    with pytest.raises(LockError, match="celulas"):
        require(d.root / "config.json")


# T2: the schema, not only the names


def test_t2_type_change_alone_fails_until_declared(d):
    d.change(BASE, pl.col("company_rows_main").cast(pl.Int32))
    result = d.run()
    assert check(result, "esquema")["situacao"] == FAIL and "company_rows_main" in check(result, "esquema")["tipos_alterados"]
    assert not result["tudo_ok"]
    d.config["declared_columns"]["type_changes"] = {"company_rows_main": ["Int64", "Int32"]}
    assert d.run()["tudo_ok"]


def test_t2_float_width_change_fails(d):
    d.change(BASE, pl.col("assets").cast(pl.Float32))
    assert check(d.run(), "esquema")["situacao"] == FAIL


def test_t2_column_order_fails(d):
    frame = pl.read_parquet(d.b / BASE)
    d.change(BASE, frame=frame.select(frame.columns[::-1]))
    assert check(d.run(), "esquema")["ordem_igual"] is False


def test_t2_new_column_must_be_declared_and_a_declared_one_must_exist(d):
    d.change(BASE, pl.lit(1).alias("nova"))
    assert check(d.run(), "esquema")["situacao"] == FAIL
    d.config["declared_columns"]["added"] = ["nova"]
    assert d.run()["tudo_ok"]
    d.config["declared_columns"]["added"] = ["nova", "outra"]
    assert check(d.run(), "esquema")["situacao"] == FAIL


# T3: winsorized copies and company history are recalculated, never accepted by cause


def test_t3_changed_winsor_passes_only_with_the_recalculation(d):
    d.cell("roa_pct", 2.5)
    d.cell("roa_pct_winsor", 2.5)
    d.cause()
    result = d.run()
    assert result["tudo_ok"]
    assert dict(zip(*cells(d.root).select("coluna", "causa").to_dict(as_series=False).values())) == {"roa_pct": "contabil", "roa_pct_winsor": "limites_recalculados"}


def test_a_cause_with_an_empty_column_list_admits_nothing_and_keeps_the_lock_running(d):
    d.config["causes"].append({"name": "sem_colunas", "max_relative_change": 0.5,
                               "source": {"kind": "keys", "path": d.source("sem_colunas.csv", [{"company_id": "A", "formation_date": D2}]),
                                          "key": ["company_id", "formation_date"], "columns": []}})
    d.cell("roa_pct", 2.5)
    d.cell("roa_pct_winsor", 2.5)
    d.cause()
    assert d.run()["tudo_ok"] and "sem_colunas" not in cells(d.root)["causa"].to_list()


def test_t3_tampered_winsor_fails_even_with_a_cause_for_the_source(d):
    d.cell("roa_pct", 2.5)
    d.cell("roa_pct_winsor", 2.6)
    d.cause()
    result = d.run()
    assert check(result, "recalculo_winsor")["situacao"] == FAIL and check(result, "celulas")["por_situacao"]["recalculo_divergente"] == 1


def test_t3_winsor_column_in_the_column_map_is_refused(d):
    d.config["column_map"]["roa_pct_winsor"] = ["roa_ttm"]
    with pytest.raises(LockError, match="recalculadas"):
        d.run()


def test_t3_winsor_that_should_have_moved_with_the_bound_fails(d):
    """The cell did not change, but the bound of B did: only a recalculation of every row sees it."""
    d.change(LIMITS, pl.when(pl.col("signal_date") == D1).then(-5.0).otherwise(pl.col("lower")).alias("lower"))
    d.cause(rows=[{"company_id": "B", "formation_date": D1, "variable": "roa_ttm"}])
    d.config["column_map"]["roa_pct"] = ["roa_ttm"]
    result = d.run()
    assert check(result, "recalculo_winsor")["celulas_divergentes"] == 1


def test_t3_inadmissible_value_must_be_na_in_the_copy(d):
    d.cell("roa_pct_winsor", 10.0, company="C")
    assert check(d.run(), "recalculo_winsor")["situacao"] == FAIL


def test_t3_value_without_a_bound_fails(d):
    d.change(LIMITS, frame=_limits().filter(pl.col("signal_date") == D1))
    assert check(d.run(), "recalculo_winsor")["valores_sem_limite"] == {"roa_pct_winsor": 2}


def test_t3_bound_nan_is_no_bound(d):
    d.change(LIMITS, pl.col("lower").replace(0.0, float("nan")))
    assert check(d.run(), "recalculo_winsor")["valores_sem_limite"] == {"roa_pct_winsor": 2}


def test_t3_history_recount_accepts_the_true_count_and_refuses_another(d):
    d.cell("complete_ampliado", True, company="C")
    d.cell("company_rows_common", 1, company="C")
    d.config["column_map"]["complete_ampliado"] = ["assets"]
    d.cause(rows=[{"company_id": "C", "formation_date": D2, "variable": "assets"}])
    result = d.run()
    assert result["tudo_ok"] and check(result, "celulas")["por_causa"]["historico_recalculado"]["celulas"] == 1
    d.cell("company_rows_common", 2, company="C")
    assert check(d.run(), "recalculo_historico")["celulas_divergentes"] == 1


def test_t3_history_that_changes_without_the_count_fails_on_every_row(d):
    d.cell("company_rows_main", 3)
    result = d.run()
    assert check(result, "recalculo_historico")["celulas_divergentes"] == 1 and not result["tudo_ok"]


def test_t3_prior_dates_count_the_predecessor(d):
    rule = d.config["history"]["columns"]["prior_eligible_formations"]
    rule["predecessors"] = [{"company_id": "C", "predecessor": "B"}]
    assert check(d.run(), "recalculo_historico")["celulas_divergentes"] == 1  # C at D2 now has the earlier date of B
    d.cell("prior_eligible_formations", 1, company="C")
    assert check(d.run(), "recalculo_historico")["situacao"] == OK


# T4: the cause is of the cell, not of the row


def test_t4_cause_of_another_column_of_the_same_row_does_not_cover_the_cell(d):
    d.cell("assets", 111.0)
    d.cause()  # admits only roa_ttm of the row
    result = d.run()
    assert check(result, "celulas")["por_situacao"] == {"sem_causa": 1} and not result["tudo_ok"]


def test_t4_column_outside_the_map_has_no_cause(d):
    d.cell("assets", 111.0)
    del d.config["column_map"]["assets"]
    d.cause(rows=[{"company_id": "A", "formation_date": D2, "variable": "assets"}])
    assert check(d.run(), "celulas")["por_situacao"] == {"sem_causa": 1}


def test_t4_map_with_unknown_column_is_refused(d):
    d.config["column_map"]["coluna_inexistente"] = ["x"]
    with pytest.raises(LockError, match="coluna_inexistente"):
        d.run()


def test_t4_company_only_source_is_refused(d):
    d.cause()
    d.config["causes"][0]["source"]["key"] = ["company_id"]
    with pytest.raises(LockError, match="além da companhia"):
        d.run()


def test_t4_source_inside_a_delivery_is_refused(d):
    d.cause()
    d.config["causes"][0]["source"]["path"] = f"entrega_b/{BASE}"
    with pytest.raises(LockError, match="fora das entregas"):
        d.run()


def test_t4_source_kinds_list_keys_and_diff(d):
    d.cell("assets", 111.0)
    d.cell("name", "novo", company="B")
    d.cell("tags", ["q"], company="C")
    listed = d.source("formacao.csv", [{"tabela": "painel", "company_id": "A", "formation_date": D2, "colunas": "x, assets"},
                                       {"tabela": "outra", "company_id": "B", "formation_date": D2, "colunas": "name"}])
    keyed = d.source("capitalizacao.csv", [{"company_id": "B", "formation_date": D2}])
    pl.DataFrame({"company_id": ["C"], "reference_date": ["2020-03-31"], "variable": ["tags"], "scope": ["a"]}).write_parquet(d.audit / "m_a.parquet")
    pl.DataFrame({"company_id": ["C"], "reference_date": ["2020-03-31"], "variable": ["tags"], "scope": ["b"]}).write_parquet(d.audit / "m_b.parquet")
    d.config["causes"] = [
        {"name": "lista", "max_relative_change": 0.5, "source": {"kind": "list", "path": listed, "key": ["company_id", "formation_date"], "columns_field": "colunas", "where": {"tabela": "painel"}}},
        {"name": "chaves", "max_relative_change": 0.5, "source": {"kind": "keys", "path": keyed, "key": ["company_id", "formation_date"], "columns": ["name"]}},
        {"name": "linhagem", "max_relative_change": 0.5, "source": {"kind": "diff", "a": "auditoria/m_a.parquet", "b": "auditoria/m_b.parquet", "key": ["company_id", "reference_date"], "column_field": "variable"}}]
    result = d.run()
    assert result["tudo_ok"] and {k: v["celulas"] for k, v in check(result, "celulas")["por_causa"].items()} == {"lista": 1, "chaves": 1, "linhagem": 1}
    assert result["fontes_das_causas"]["lista"]["formacao.csv"]


def test_t4_filter_of_the_source_is_respected(d):
    d.cell("name", "novo", company="B")
    listed = d.source("formacao.csv", [{"tabela": "outra", "company_id": "B", "formation_date": D2, "colunas": "name"}])
    d.config["causes"] = [{"name": "lista", "max_relative_change": 0.5, "source": {"kind": "list", "path": listed, "key": ["company_id", "formation_date"], "columns_field": "colunas", "where": {"tabela": "painel"}}}]
    result = d.run()
    assert not result["tudo_ok"] and result["causas_sem_celula"] == ["lista"]


# T5: magnitude of value -> value by cause, with nominal exceptions; NA changes apart


def test_t5_value_change_above_the_limit_fails(d):
    d.cell("assets", 1000.0)
    d.cause(rows=[{"company_id": "A", "formation_date": D2, "variable": "assets"}], max_relative=0.05)
    result = d.run()
    assert check(result, "celulas")["por_situacao"] == {"acima_do_limite": 1} and not result["tudo_ok"]
    assert cells(d.root)["causa"].to_list() == ["contabil"]


def test_t5_limit_is_mandatory(d):
    d.cause()
    del d.config["causes"][0]["max_relative_change"]
    with pytest.raises(LockError, match="max_relative_change"):
        d.run()


def test_t5_nominal_exception_needs_a_reason_and_passes_only_its_cell(d):
    d.cell("assets", 1000.0)
    d.cell("assets", 2000.0, company="B")
    exception = {"key": {"company_id": "A", "formation_date": D2}, "column": "assets", "reason": "caso conferido no PDF"}
    d.cause(rows=[{"company_id": c, "formation_date": D2, "variable": "assets"} for c in "AB"], max_relative=0.05, exceptions=[exception])
    assert check(d.run(), "celulas")["por_situacao"] == {"acima_do_limite": 1, "com_causa": 1}
    d.config["causes"][0]["exceptions"][0].pop("reason")
    with pytest.raises(LockError, match="motivo"):
        d.run()


def test_t5_absolute_limit_covers_a_small_value(d):
    d.cell("assets", 110.5)
    d.cause(rows=[{"company_id": "A", "formation_date": D2, "variable": "assets"}], max_relative=0.0001, max_absolute_change=1.0)
    assert d.run()["tudo_ok"]


def test_t5_second_cause_can_take_a_cell_above_the_first_limit(d):
    d.cell("assets", 1000.0)
    rows = [{"company_id": "A", "formation_date": D2, "variable": "assets"}]
    d.cause(name="pequena", rows=rows, max_relative=0.05)
    d.cause(name="grande", rows=rows, max_relative=0.95)
    result = d.run()
    assert result["tudo_ok"] and list(check(result, "celulas")["por_causa"]) == ["grande"]


def test_t5_na_changes_count_apart_and_have_no_magnitude(d):
    d.cell("assets", None)
    at = (pl.col("company_id") == "B") & (pl.col("signal_date").dt.strftime("%Y-%m-%d") == D2)
    pl.read_parquet(d.a / BASE).with_columns(pl.when(at).then(None).otherwise(pl.col("assets")).alias("assets")).write_parquet(d.a / BASE)
    d.cause(rows=[{"company_id": c, "formation_date": D2, "variable": "assets"} for c in "AB"], max_relative=0.01)
    result = d.run()
    assert check(result, "celulas")["por_causa"]["contabil"] == {"celulas": 2, "na_valor": 1, "valor_na": 1} and result["tudo_ok"]


# Limits tables


def test_changed_bound_needs_a_cause_on_its_date(d):
    d.change(LIMITS, pl.when(pl.col("signal_date") == D2).then(11.0).otherwise(pl.col("upper")).alias("upper"))
    result = d.run()
    assert check(result, "limites")["por_situacao"] == {"sem_causa": 1}


def test_bound_passes_with_a_source_cell_of_the_variable_outside_the_base(d):
    d.change(LIMITS, pl.when(pl.col("signal_date") == D2).then(11.0).otherwise(pl.col("upper")).alias("upper"))
    d.cause(rows=[{"company_id": "FORA", "formation_date": D2, "variable": "roa_ttm"}])
    assert d.run()["tudo_ok"]


def test_bound_passes_with_a_cell_of_the_variable_with_cause_on_the_date(d):
    d.change(LIMITS, pl.when(pl.col("signal_date") == D2).then(11.0).otherwise(pl.col("upper")).alias("upper"))
    d.cell("roa_pct", 3.0)
    d.cell("roa_pct_winsor", 3.0)
    path = d.source("c.csv", [{"company_id": "A", "reference_date": "2020-03-31", "variable": "roa_ttm"}])
    d.config["causes"] = [{"name": "pit", "max_relative_change": 0.9, "source": {"kind": "long", "path": path, "key": ["company_id", "reference_date"], "column_field": "variable"}}]
    assert d.run()["tudo_ok"]


def test_bound_above_the_magnitude_fails_unless_nominal(d):
    d.change(LIMITS, pl.when(pl.col("signal_date") == D2).then(100.0).otherwise(pl.col("upper")).alias("upper"))
    d.cause(rows=[{"company_id": "FORA", "formation_date": D2, "variable": "roa_ttm"}])
    assert check(d.run(), "limites")["por_situacao"] == {"acima_do_limite": 1}
    d.config["winsorization"]["exceptions"] = [{"variable": "roa_pct", "signal_date": D2, "reason": "conferido"}]
    assert d.run()["tudo_ok"]


def test_bound_row_retired_needs_a_cause(d):
    d.change(LIMITS, frame=pl.concat([_limits(), _limits().with_columns(pl.lit("assets").alias("variable"))]))
    assert check(d.run(), "limites")["por_situacao"] == {"sem_causa": 2}


def test_bound_noise_inside_the_tolerance_is_no_change(d):
    d.change(LIMITS, (pl.col("upper") * (1 + 1e-14)).alias("upper"))
    assert check(d.run(), "limites")["celulas_alteradas"] == 0


# T6: scenario counts and declared lists


def test_t6_count_inside_the_tolerance_passes_and_is_reported(d):
    d.change("sensibilidade.parquet", pl.col("observations") + 3)
    result = d.run()
    assert check(result, "cenarios")["situacao"] == OK and len(check(result, "cenarios")["contagens_alteradas"]) == 2


def test_t6_count_above_the_tolerance_fails_unless_nominal(d):
    d.change("sensibilidade.parquet", pl.when(pl.col("scenario") == "main").then(200).otherwise(pl.col("observations")).alias("observations"))
    assert check(d.run(), "cenarios")["acima_da_tolerancia"]["main"]["observations"] == {"v1.1": 100.0, "v1.2": 200.0}
    d.config["scenarios"]["exceptions"] = {"main": "linhas novas declaradas"}
    assert check(d.run(), "cenarios")["situacao"] == OK


@pytest.mark.parametrize("lists,situation", [({}, FAIL), ({"added": ["novo"], "removed": ["sem_x"]}, OK), ({"added": ["novo", "fantasma"], "removed": ["sem_x"]}, FAIL)])
def test_t6_new_and_removed_scenarios_must_be_declared(d, lists, situation):
    d.change("sensibilidade.parquet", pl.col("scenario").replace("sem_x", "novo"))
    d.config["scenarios"].update(lists)
    assert check(d.run(), "cenarios")["situacao"] == situation


def test_t6_tolerance_is_mandatory(d):
    d.config["scenarios"]["tolerance"] = {}
    with pytest.raises(LockError, match="tolerância"):
        d.run()


# T10: real labels


@pytest.mark.parametrize("labels", [{}, {"a": "v1"}, {"a": "v1", "b": "v1"}, {"a": "", "b": "v2"}])
def test_t10_labels_are_required_and_different(d, labels):
    d.config["labels"] = labels
    with pytest.raises(LockError, match="rótulos"):
        d.run()


def test_t10_outputs_carry_the_real_labels(d):
    d.cell("assets", 111.0)
    result = d.run()
    assert set(result["entradas"]) == {"v1.1", "v1.2"} and result["entradas"]["v1.2"]["pasta"].endswith("entrega_b")
    written = cells(d.root)
    assert written["rotulo_a"].to_list() == ["v1.1"] and written["rotulo_b"].to_list() == ["v1.2"]


# Dictionary


def test_dictionary_altered_new_and_removed_against_the_lists(d):
    d.change("dicionario.parquet", frame=pl.DataFrame({"variable": ["roa_pct", "nova"], "definition": ["ROA novo", "x"], "unit": ["pp", "x"]}))
    assert check(d.run(), "dicionario")["situacao"] == FAIL
    d.config["dictionary"].update(altered=["roa_pct"], added=["nova"], removed=["assets"])
    assert check(d.run(), "dicionario")["situacao"] == OK
    d.config["dictionary"]["altered"] = ["roa_pct", "assets"]  # declared and not found
    assert check(d.run(), "dicionario")["situacao"] == FAIL


# Rows


def _extra_row(d) -> pl.DataFrame:
    frame = pl.read_parquet(d.b / BASE)
    return pl.concat([frame, frame.filter(pl.col("company_id") == "C").with_columns(pl.lit("D").alias("company_id"))])


def test_new_row_needs_a_cause_by_the_full_key(d):
    d.change(BASE, frame=_extra_row(d))
    result = d.run()
    assert check(result, "linhas")["sem_causa"] == 1 and not result["tudo_ok"]
    path = d.source("linhas.csv", [{"company_id": "D", "formation_date": D2}])
    d.config["row_causes"] = [{"name": "recuperada", "direction": "nova", "source": {"path": path}}]
    d.change("estado_empresa_data.parquet", frame=pl.concat([_state(), pl.DataFrame({"company_id": ["D"], "formation_date": [D2], "formation_eligible": [True]})]))
    assert d.run()["tudo_ok"]


def test_company_level_row_cause_is_refused(d):
    d.change(BASE, frame=_extra_row(d))
    path = d.source("linhas.csv", [{"company_id": "D"}])
    d.config["row_causes"] = [{"name": "companhia", "direction": "nova", "source": {"path": path}}]
    with pytest.raises(LockError, match="chave inteira"):
        d.run()


def test_retired_row_cause_does_not_cover_a_new_row(d):
    d.change(BASE, frame=_extra_row(d))
    path = d.source("linhas.csv", [{"company_id": "D", "formation_date": D2}])
    d.config["row_causes"] = [{"name": "retirada", "direction": "retirada", "source": {"path": path}}]
    assert check(d.run(), "linhas")["sem_causa"] == 1


def test_row_retired_needs_a_cause_and_moves_the_bound_of_its_date(d):
    frame = pl.read_parquet(d.b / BASE).filter(~((pl.col("company_id") == "C")))
    d.change(BASE, frame=frame)
    d.change(LIMITS, pl.when(pl.col("signal_date") == D2).then(11.0).otherwise(pl.col("upper")).alias("upper"))
    assert check(d.run(), "linhas")["sem_causa"] == 1
    path = d.source("linhas.csv", [{"company_id": "C", "formation_date": D2}])
    d.config["row_causes"] = [{"name": "saiu", "direction": "retirada", "source": {"path": path}}]
    assert d.run()["tudo_ok"]


def test_repeated_key_aborts(d):
    frame = pl.read_parquet(d.b / BASE)
    d.change(BASE, frame=pl.concat([frame, frame.head(1)]))
    with pytest.raises(LockError, match="chave repetida"):
        d.run()


# Numeric comparison


@pytest.mark.parametrize("value,differs", [(110.0 * (1 + 5e-13), False), (110.0 * (1 + 1e-10), True), (float("nan"), True), (float("inf"), True)])
def test_numeric_tolerance_never_covers_nan_or_infinity(d, value, differs):
    d.cell("assets", value)
    assert (check(d.run(), "celulas")["total"] == 1) is differs


def test_tolerance_is_configurable(d):
    d.cell("assets", 110.0 * (1 + 1e-10))
    d.config["tolerance"] = {"relative": 1e-9}
    assert check(d.run(), "celulas")["total"] == 0


def test_list_columns_are_compared(d):
    d.cell("tags", ["x", "w"])
    assert check(d.run(), "celulas")["por_coluna"] == {"tags": 1}
    assert cells(d.root)["valor_b"].to_list() == ["x|w"]


def test_date_key_as_datetime_against_text_in_a_source(d):
    d.cell("assets", 111.0)
    d.cause(rows=[{"company_id": "A", "formation_date": D2 + "T00:00:00.000", "variable": "assets"}])
    assert d.run()["tudo_ok"]


# Configuration


@pytest.mark.parametrize("section", ["winsorization", "history", "dictionary", "scenarios", "causes"])
def test_missing_section_aborts(d, section):
    del d.config[section]
    with pytest.raises(LockError, match=section):
        d.run()


def test_unknown_key_aborts(d):
    d.config["winsorisation"] = None
    with pytest.raises(LockError, match="winsorisation"):
        d.run()


def test_null_section_is_declared_waived(d):
    d.config.update(winsorization=None, history=None, dictionary=None, scenarios=None)
    d.config["column_map"].update(roa_pct_winsor=["roa_ttm"], company_rows_main=["x"])
    result = d.run()
    assert result["tudo_ok"] and {c["checagem"] for c in result["checagens"] if c["situacao"] == WAIVED} == {"recalculo_winsor", "limites", "recalculo_historico", "dicionario", "cenarios"}


def test_empty_cause_list_with_a_changed_cell_fails(d):
    d.cell("assets", 111.0)
    result = d.run()
    assert check(result, "celulas")["por_situacao"] == {"sem_causa": 1} and not result["tudo_ok"]
