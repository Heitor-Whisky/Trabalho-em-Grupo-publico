"""Panel release locks: previous keys compared column by column by company; gap lock classes; ICPC 09 agreement; delivery columns."""
import polars as pl

from marketdata.services import panel_release as pr


def test_compare_previous_reports_changes_by_company_with_allowed_causes():
    old = pl.DataFrame(dict(company_id=["A", "A", "B"], reference_date=["2020-03-31", "2020-06-30", "2020-03-31"], x=[1.0, 2.0, 3.0], s=["a", "b", "c"]))
    new = old.with_columns(pl.when(pl.col("company_id") == "B").then(3.0 + 1e-12).otherwise(pl.col("x")).alias("x"),
                           pl.when((pl.col("company_id") == "A") & (pl.col("reference_date") == "2020-06-30")).then(pl.lit("z")).otherwise(pl.col("s")).alias("s"))
    new = pl.concat([new, pl.DataFrame(dict(company_id=["C"], reference_date=["2020-03-31"], x=[9.0], s=["n"]))])
    changes = pr.compare_previous(old, new, {"A": "documentada"})
    assert changes.to_dicts() == [dict(coluna="s", company_id="A", linhas=1, causa="documentada")]  # floats within 1e-9 relative are equal
    assert pr.compare_previous(old, new, {})["causa"].to_list() == ["INESPERADA"]


def test_gap_lock_accepts_new_companies_and_explained_counts_only():
    gate = pl.DataFrame(dict(failure=["key_universe_changed", "internal_count_increased_for_cause", "internal_count_increased_for_cause"],
                             company_id=["N", None, None], variable=["v", "v", "w"], cause=[None, "c", "c"], before=[None, 1, 1], after=[None, 2, 3]))
    cells = pl.DataFrame(dict(company_id=["N", "N"], variable=["v", "w"], primary_cause=["c", "c"], gap_state=["internal", "internal"]))
    classes = pr.classify_gate(gate, ["N"], cells)["classe"].to_list()
    assert classes == ["companhia_nova_ou_com_mudanca_documentada", "contagem_por_causa_explicada", "inesperada"]


def test_agreement_and_delivery_columns():
    frame = pl.DataFrame(dict(icpc=[None, 1.0, 1000.0, 1000.0], owners=[1.0, None, 4500.0, 9000.0]))
    assert frame.select(pr.agreement(pl.col("icpc"), pl.col("owners")).alias("a"))["a"].to_list() == ["sem_icpc09", "sem_oficial", "concorda", "diverge"]
    assert pr.delivery_column("revenue_ttm_restated") and pr.delivery_column("lease_regime") and not pr.delivery_column("revenue_ttm")
