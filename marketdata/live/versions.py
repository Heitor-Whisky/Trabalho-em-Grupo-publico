"""Document versions left out of the inputs: a first version with a proven filling error, replaced by its restatement (step 5b of the plan of 28/11/2026).

The point-in-time rule reads the first version filed, because it is what the market knew. A first version can carry a filling error that the company fixes in a
restatement days later: the Smart Fit ITR 2T26 (160180) repeated the individual revenue in the consolidated column, and version 2 (160235) fixed it the next
day; its DFP 2022 (124210) has the same defect. The researcher decided on 28/11/2026 (decision 3 of the plan): with the error proven, the restatement replaces
the first version, and the knowledge date is the restatement's. Leaving the first version out of the inputs does exactly that, as the v15.1 run did with the
283 RAD versions of swapped scale: the restatement becomes the observation of its reference, filed when it was filed, and the panel marks the row with
``first_version_missing_alert`` (filing version above 1).

The proof is one rule, equal for every company (``proven``): in a window of the current period the version has the consolidated revenue (3.01) equal to the
individual one and not zero, and a later version of the same document has the consolidated revenue of the same window different from the individual one and
from the first version's. The comparative is not part of the proof: the Smart Fit DFP 2022 repeats the individual revenue in both years, which the curation
detector ``consolidado_igual_individual`` (it asks for comparatives apart) does not catch. Without a later version that fixes it there is nothing to replace
it with, and the version stays. Measured on vivo_bloco7_1 (20,937 documents): 35 versions with equal revenue and a later version, two proven (124210, 160180).

``versionado/live/versoes_fora.json`` lists the versions left out, each with its proof file; a person writes it after reading ``proven``:

    {"versao": "...", "data": "AAAA-MM-DD", "decisao": "...",
     "versoes": [{"document_id": "160180", "document_key": "...", "substituta": "<document_key of the restatement>", "motivo": "...", "prova": "<file>"}]}
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.live import curation
from marketdata.utils.paths import localizar

FILE = Path("versionado/live/versoes_fora.json")
FIELDS = ("document_id", "document_key", "substituta", "motivo", "prova")


class VersionsError(ValueError):
    """A list of versions left out that does not prove what it removes."""


def load(root: Path) -> list:
    """The entries of FILE, checked; an empty list when the file does not exist."""
    path = Path(root) / FILE
    if not path.exists():
        return []
    data = json.loads(path.read_text("utf8"))
    for field in ("versao", "data", "decisao", "versoes"):
        if not data.get(field):
            raise VersionsError(f"{FILE}: falta {field}")
    date.fromisoformat(data["data"])
    seen = set()
    for entry in data["versoes"]:
        missing = [f for f in FIELDS if not entry.get(f)]
        if missing:
            raise VersionsError(f"{FILE}: {entry.get('document_id')}: faltam {missing}")
        if not localizar(entry["prova"], root).exists():  # the proof may be in versionado/ (13/12/2026), where the file still names data/
            raise VersionsError(f"{FILE}: {entry['document_id']}: prova ausente: {entry['prova']}")
        if entry["document_key"].rsplit("|", 1)[-1] != str(entry["document_id"]) or entry["substituta"] == entry["document_key"]:
            raise VersionsError(f"{FILE}: {entry['document_id']}: chave do documento ou substituta incoerente")
        if entry["document_id"] in seen:
            raise VersionsError(f"{FILE}: versão repetida: {entry['document_id']}")
        seen.add(entry["document_id"])
    return data["versoes"]


def ids(root: Path) -> list:
    return sorted(str(e["document_id"]) for e in load(root))


def proven(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """Versions whose consolidated revenue repeats the individual one, proven by a later version of the same document that fixes it.

    ``accounts``: rows with curation.ACCOUNT_COLUMNS; ``documents``: document_key, document_id, company_id, document_type, reference_date, filing_version,
    filing_date. One row per version and window found, with the later version that proves it and the revenue of both."""
    docs = documents.with_columns(pl.col("document_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    revenue = (accounts.filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == curation.REVENUE) & (pl.col("exercise_order") == "ÚLTIMO"))
               .with_columns(pl.col("document_id").cast(pl.String), pl.col("analytic_value").cast(pl.Float64))
               .group_by("document_id", "start_date", "end_date")
               .agg(pl.col("analytic_value").filter(pl.col("consolidated")).first().alias("consolidado"), pl.col("analytic_value").filter(~pl.col("consolidated")).first().alias("individual")))
    own = revenue.filter((pl.col("consolidado") == pl.col("individual")) & (pl.col("consolidado") != 0)).rename({"consolidado": "consolidado_v1", "individual": "individual_v1"})
    if not own.height:
        return pl.DataFrame(schema={"document_id": pl.String})
    same = ["company_id", "document_type", "reference_date"]
    first = docs.join(own.select("document_id").unique(), on="document_id").select(*same, "document_id", "document_key", "filing_version", "filing_date")
    later = docs.select(*same, pl.col("document_id").alias("substituta_id"), pl.col("document_key").alias("substituta"), pl.col("filing_version").alias("versao_substituta"),
                        pl.col("filing_date").alias("entrega_substituta"))
    pairs = first.join(later, on=same).filter(pl.col("versao_substituta") > pl.col("filing_version"))
    fix = revenue.rename({"document_id": "substituta_id", "consolidado": "consolidado_substituta", "individual": "individual_substituta"})
    both = pairs.join(own, on="document_id").join(fix, on=["substituta_id", "start_date", "end_date"])
    ok = both.filter((pl.col("consolidado_substituta") != pl.col("individual_substituta")) & (pl.col("consolidado_substituta") != pl.col("consolidado_v1")))
    # the earliest later version that fixes it replaces the first one
    return (ok.sort("versao_substituta").unique(["document_id", "start_date", "end_date"], keep="first").sort("company_id", "document_id", "start_date")
            .select("company_id", "document_type", "reference_date", "document_id", "document_key", "filing_version", "filing_date", "substituta", "versao_substituta",
                    "entrega_substituta", "start_date", "end_date", "consolidado_v1", "individual_v1", "consolidado_substituta", "individual_substituta"))
