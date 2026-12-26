"""Revenue presentation breaks within a fiscal year (step 5a of the plan of 28/11/2026).

A quarterly report (ITR) brings the quarter alone and the year to date. When the company changes how it presents revenue in the middle of the
year, the quarter its new document reports does not match its year to date minus the year to date of the document before: Hapvida 2024 and
2025 present the first and second quarters net of the insurance expense and the third quarter and the year gross. A TTM summed from four
quarters that holds such a quarter adds quarters of two presentations (Hapvida 31/03/2025: R$ 17.1 bi, against R$ 28.9 bi for the year 2024).

The proof is one rule, equal for every company (``presentation_breaks``): in the first version of an ITR, the revenue (3.01) of the quarter alone
differs from the difference of the years to date by more than ``LIMIT`` of the quarter and more than ``FLOOR``. It says the numbers disagree, not
why (reclassification, restatement, discontinued operation or an error of the document).

The researcher's rule (29/11/2026): a sum of four quarters that holds a break gives way to the engine's prior annual + year to date - prior year
to date, marked; without that route the TTM stays empty with its cause. The engine applies it from ``presentation_break_guard`` of the accepted
quarters (``marketdata/services/accepted_quarters.py``); ``guard`` writes that key and ``preparar --quebras-receita`` puts it in the run's contracts.

Limits: a break seen only in a first quarter or in the annual is not found (there is no quarter alone to compare); two years to date that change
presentation together cancel out; the fiscal year must start in January.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live import curation
from marketdata.utils.paths import localizar

LIMIT, FLOOR = 0.05, 1_000_000.0  # 5% and R$ 1 million: below that it is rounding or a small adjustment
QUARTERS = ("revenue_quarter", "round7__revenue_quarter")
# TTM cells whose documents a person read (30/11/2026): 004448 31/03/2026, the comparative repeats a first quarter the next ITR corrects, so the sum
# stands; 003182 31/03/2014, the first quarter of the new presentation is in no document, so neither route does. Each entry carries its proof.
OVERRIDES = Path("versionado/live/quebras_excecoes.json")
ACTIONS = ("keep_sum", "empty", "proven_value")
VIEWS = ("pit", "reapresentado")  # an exception may hold in one view only (visoes): in the other the cell stays empty, since nothing proves it there
# (Hapvida 2024, 30/11/2026: the values proven with the annual known at the date are not the restated view's, whose annual the DFP 2024 corrected)
OTHER_VIEW = "vazia"  # outra_visao of an exception for one view: a person read the other view too, and the cell stays empty even where the engine has a value
PROVEN = ("value", "documents", "accounts", "known_at")  # proven_value: the TTM in the engine's unit (R$), the document_id and accounts it used, the
# filing date of the last of them (a cell whose cutoff is earlier stays empty: the value was not known then)
COLUMNS = {"company_id": pl.String, "consolidated": pl.Boolean, "reference_date": pl.String, "document_id": pl.String, "direto": pl.Float64,
           "acumulado": pl.Float64, "acumulado_anterior": pl.Float64, "diferenca": pl.Float64, "dif_rel": pl.Float64}


def presentation_breaks(accounts: pl.DataFrame, documents: pl.DataFrame, limit: float = LIMIT, floor: float = FLOOR) -> pl.DataFrame:
    """The (company, scope, quarter end) whose first ITR version reports the quarter's revenue apart from the difference of the years to date.

    ``accounts``: rows with curation.ACCOUNT_COLUMNS; ``documents``: document_id, company_id, document_type, reference_date, filing_version."""
    docs = documents.select(pl.col("document_id").cast(pl.String), "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "filing_version")
    first = docs.sort("filing_version").unique(["company_id", "document_type", "reference_date"], keep="first")
    revenue = (accounts.filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == curation.REVENUE) & (pl.col("exercise_order") == "ÚLTIMO"))
               .with_columns(pl.col("document_id").cast(pl.String), pl.col("analytic_value").cast(pl.Float64),
                             pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10))
               .join(first.select("document_id", "document_type", pl.col("reference_date").alias("ref")), on="document_id")
               .filter(pl.col("end_date") == pl.col("ref"))
               .group_by("company_id", "consolidated", "document_id", "document_type", "start_date", "end_date").agg(pl.col("analytic_value").first()))
    ytd = (revenue.filter(pl.col("start_date").str.slice(5, 5) == "01-01")
           .sort("document_type").unique(["company_id", "consolidated", "end_date"], keep="first")  # DFP and ITR at one date: the DFP
           .select("company_id", "consolidated", "end_date", pl.col("analytic_value").alias("acumulado")))
    end = pl.col("end_date").str.to_date()
    direct = (revenue.filter((pl.col("document_type") == "ITR") & (pl.col("start_date").str.slice(5, 5) != "01-01")
                             & (pl.col("start_date").str.to_date() == end.dt.offset_by("-2mo").dt.month_start()))
              .select("company_id", "consolidated", "document_id", "end_date", pl.col("analytic_value").alias("direto"),
                      end.dt.offset_by("-3mo").dt.month_end().cast(pl.String).alias("anterior")))
    before = ytd.select("company_id", "consolidated", pl.col("end_date").alias("anterior"), pl.col("acumulado").alias("acumulado_anterior"))
    d = direct.join(ytd, on=["company_id", "consolidated", "end_date"]).join(before, on=["company_id", "consolidated", "anterior"])
    d = d.with_columns((pl.col("acumulado") - pl.col("acumulado_anterior")).alias("diferenca")).drop_nulls(["direto", "diferenca"])
    gap = (pl.col("direto") - pl.col("diferenca")).abs()
    d = d.with_columns((gap / pl.max_horizontal(pl.col("direto").abs(), pl.lit(1.0))).alias("dif_rel"))
    out = d.filter((pl.col("dif_rel") > limit) & (gap > floor)).rename({"end_date": "reference_date"})
    return out.select(list(COLUMNS)).cast(COLUMNS).sort("company_id", "consolidated", "reference_date")


def overrides(root: Path) -> list:
    """The entries of OVERRIDES, checked: company_id, consolidated, reference_date (of the TTM), action (keep_sum, empty or proven_value with value, documents,
    accounts and known_at), motivo and an existing proof file. An empty list when the file does not exist."""
    path = Path(root) / OVERRIDES
    if not path.exists():
        return []
    data = json.loads(path.read_text("utf8"))
    seen, out = set(), []
    for e in data.get("excecoes") or []:
        missing = [f for f in ("company_id", "consolidated", "reference_date", "action", "motivo", "proof") if e.get(f) in (None, "")]
        if missing or e["action"] not in ACTIONS:
            raise ValueError(f"{OVERRIDES}: {e.get('company_id')} {e.get('reference_date')}: faltam {missing} ou ação fora de {ACTIONS}")
        if e["action"] == "proven_value":
            lacking = [f for f in PROVEN if e.get(f) in (None, "", [])]
            if lacking or not isinstance(e["documents"], list) or not isinstance(e["accounts"], list):
                raise ValueError(f"{OVERRIDES}: {e['company_id']} {e['reference_date']}: proven_value exige {list(PROVEN)}; faltam {lacking}")
            try:
                float(e["value"])
            except (TypeError, ValueError):
                raise ValueError(f"{OVERRIDES}: {e['company_id']} {e['reference_date']}: valor não numérico: {e['value']!r}") from None
        views = e.get("visoes", list(VIEWS))
        if not isinstance(views, list) or not views or set(views) - set(VIEWS):
            raise ValueError(f"{OVERRIDES}: {e['company_id']} {e['reference_date']}: visoes tem de ser uma lista não vazia de {VIEWS}")
        if "outra_visao" in e and (e["outra_visao"] != OTHER_VIEW or sorted(views) == sorted(VIEWS)):
            raise ValueError(f"{OVERRIDES}: {e['company_id']} {e['reference_date']}: outra_visao só aceita {OTHER_VIEW!r}, numa exceção de uma visão só")
        if not localizar(e["proof"], root).exists():  # the proof may be in versionado/ (13/12/2026), where the file still names data/
            raise ValueError(f"{OVERRIDES}: prova ausente: {e['proof']}")
        key = (e["company_id"], bool(e["consolidated"]), e["reference_date"][:10])
        if key in seen:
            raise ValueError(f"{OVERRIDES}: exceção repetida: {key}")
        seen.add(key)
        entry = {"company_id": key[0], "consolidated": key[1], "reference_date": key[2], "action": e["action"], "proof": e["proof"]}
        if sorted(views) != sorted(VIEWS):
            entry["visoes"] = sorted(views)
        if "outra_visao" in e:
            entry["outra_visao"] = e["outra_visao"]
        if e["action"] == "empty":
            entry["withdraw"] = True  # the person decided the cell: the value the engine has goes too (26/12/2026)
        if e["action"] == "proven_value":
            entry |= {"value": str(e["value"]), "documents": [str(d) for d in e["documents"]], "accounts": [str(a) for a in e["accounts"]],
                      "known_at": str(e["known_at"])[:10]}
        out.append(entry)
    return out


def for_view(exceptions, view: str) -> list:
    """The exceptions as one view reads them: one that holds in the other view only leaves the cell empty, with its proof; a
    value the engine has there stands, unless the person read that view too (outra_visao)."""
    out = []
    for e in exceptions:
        e = {k: v for k, v in e.items() if k not in ("visoes", "outra_visao")} if view in e.get("visoes", VIEWS) else \
            {"company_id": e["company_id"], "consolidated": e["consolidated"], "reference_date": e["reference_date"], "action": "empty", "proof": e["proof"],
             **({"withdraw": True} if e.get("outra_visao") else {})}
        out.append(e)
    return out


def guard(breaks: pl.DataFrame, version: str, quarters: tuple = QUARTERS, exceptions: list = ()) -> dict:
    """The ``presentation_break_guard`` key of the accepted quarters: each break for each quarterly revenue variable the contract declares, and the
    TTM cells a person decided from the documents (already read for one view, ``for_view``)."""
    rows = breaks.select("company_id", "consolidated", "reference_date").unique().sort("company_id", "consolidated", "reference_date").to_dicts()
    return {"version": version, "rule": f"ITR first version: quarter alone vs years to date, > {LIMIT:.0%} and > R$ {FLOOR:,.0f}",
            "quarters": list(quarters), "breaks": [{"quarter": q, **r} for q in quarters for r in rows], "overrides": list(exceptions)}
