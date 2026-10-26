"""Versions of a filed document that may be the information of a formation (v15.1): superseded before the first formation, and wrong
quarters proven by the document's own year to date."""
import polars as pl

from marketdata.sources.cvm.version_selection import formation_calendar, self_evident_quarter_errors, superseded_before_first_formation


def docs(rows):
    return pl.DataFrame(rows, schema=["document_key", "company_id", "document_type", "reference_date", "filing_version", "filing_date"], orient="row")


def test_calendar_is_the_quarter_ends():
    assert formation_calendar("2011-06-30", "2012-06-30") == ["2011-06-30", "2011-09-30", "2011-12-31", "2012-03-31", "2012-06-30"]


def test_a_version_replaced_before_its_first_formation_never_was_information():
    cal = formation_calendar("2021-06-30", "2023-12-31")
    d = docs([
        # Iochpe-Maxion ITR 1T23: v2 the same day
        ("A|ITR|2023-03-31|1|125917", "A", "ITR", "2023-03-31", 1, "2023-05-08"),
        ("A|ITR|2023-03-31|2|125941", "A", "ITR", "2023-03-31", 2, "2023-05-08"),
        # Coelce ITR 3T21: v2 and v3 before the formation of 31/12/2021
        ("B|ITR|2021-09-30|1|109235", "B", "ITR", "2021-09-30", 1, "2021-10-27"),
        ("B|ITR|2021-09-30|2|109368", "B", "ITR", "2021-09-30", 2, "2021-11-03"),
        ("B|ITR|2021-09-30|3|109442", "B", "ITR", "2021-09-30", 3, "2021-11-04"),
        # replaced after its first formation: it was the information of 30/09/2022 and stays
        ("C|ITR|2022-06-30|1|1", "C", "ITR", "2022-06-30", 1, "2022-08-10"),
        ("C|ITR|2022-06-30|2|2", "C", "ITR", "2022-06-30", 2, "2022-10-05"),
    ])
    out = superseded_before_first_formation(d, cal)
    got = dict(zip(out["document_key"], out["successor"]))
    assert got == {"A|ITR|2023-03-31|1|125917": "A|ITR|2023-03-31|2|125941", "B|ITR|2021-09-30|1|109235": "B|ITR|2021-09-30|3|109442",
                   "B|ITR|2021-09-30|2|109368": "B|ITR|2021-09-30|3|109442"}
    assert out.filter(pl.col("document_key").str.starts_with("B|"))["first_formation"].to_list() == ["2021-12-31", "2021-12-31"]


def test_a_quarter_that_does_not_close_with_its_own_year_to_date_is_an_error_and_a_restatement_is_not():
    d = docs([
        ("P|ITR|2021-06-30|1|10", "P", "ITR", "2021-06-30", 1, "2021-08-01"),
        ("P|ITR|2021-09-30|1|11", "P", "ITR", "2021-09-30", 1, "2021-10-27"),
        ("P|ITR|2021-09-30|2|12", "P", "ITR", "2021-09-30", 2, "2022-03-10"),
        ("R|ITR|2021-06-30|1|20", "R", "ITR", "2021-06-30", 1, "2021-08-01"),
        ("R|ITR|2021-09-30|1|21", "R", "ITR", "2021-09-30", 1, "2021-10-27"),
        ("R|ITR|2021-09-30|2|22", "R", "ITR", "2021-09-30", 2, "2022-03-10"),
    ])
    lines = pl.DataFrame([
        # P: the quarter of v1 (4,750,879) does not close with 9M - 6M (83,043); v2 corrects only the quarter
        ("P|ITR|2021-06-30|1|10", True, "3.11", "2021-01-01", "2021-06-30", 276239e3, 1000.0),
        ("P|ITR|2021-09-30|1|11", True, "3.11", "2021-07-01", "2021-09-30", 4750879e3, 1000.0),
        ("P|ITR|2021-09-30|1|11", True, "3.11", "2021-01-01", "2021-09-30", 359282e3, 1000.0),
        ("P|ITR|2021-09-30|2|12", True, "3.11", "2021-07-01", "2021-09-30", 83043e3, 1000.0),
        ("P|ITR|2021-09-30|2|12", True, "3.11", "2021-01-01", "2021-09-30", 359282e3, 1000.0),
        # R: v1 closes; v2 restates the year to date too (a revision, not an error)
        ("R|ITR|2021-06-30|1|20", True, "3.11", "2021-01-01", "2021-06-30", 200e6, 1000.0),
        ("R|ITR|2021-09-30|1|21", True, "3.11", "2021-07-01", "2021-09-30", 100e6, 1000.0),
        ("R|ITR|2021-09-30|1|21", True, "3.11", "2021-01-01", "2021-09-30", 300e6, 1000.0),
        ("R|ITR|2021-09-30|2|22", True, "3.11", "2021-07-01", "2021-09-30", 150e6, 1000.0),
        ("R|ITR|2021-09-30|2|22", True, "3.11", "2021-01-01", "2021-09-30", 350e6, 1000.0),
    ], schema=["document_key", "consolidated", "account_code", "start_date", "end_date", "value", "unit"], orient="row")
    out = self_evident_quarter_errors(d, lines, ["P|ITR|2021-09-30|1|11", "R|ITR|2021-09-30|1|21"])
    assert out["document_key"].to_list() == ["P|ITR|2021-09-30|1|11"] and out["successor"].to_list() == ["P|ITR|2021-09-30|2|12"]
