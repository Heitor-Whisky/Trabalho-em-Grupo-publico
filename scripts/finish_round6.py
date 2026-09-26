"""Generate round6 diagnostics and delivery tables without modifying earlier rounds."""
from datetime import date, datetime, timezone
import calendar
import json
from pathlib import Path
import sys
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from marketdata.services.quarterly_research import QuarterlyResearch, save_table, dump
from marketdata.utils.files import compute_file_sha256

R = Path("data/research/round6")
S = Path("data/research/round5")


def table(name, df, csv=True):
    save_table(R / (name + ".parquet"), df)
    if csv:
        flat = df.with_columns([pl.col(c).map_elements(lambda v: json.dumps(v.to_list() if hasattr(v, "to_list") else v, ensure_ascii=False, default=str), return_dtype=pl.String).alias(c)
                               for c, t in df.schema.items() if t.is_nested()])
        flat.write_csv(R / (name + ".csv"))


def main():
    f = pl.read_parquet(R / "full_fundamentals.parquet")
    a = pl.read_parquet(R / "candidate_accounts.parquet")
    d = pl.read_parquet(R / "documents.parquet")
    included = pl.read_parquet(S / "included_companies.parquet")
    keys = ["company_id", "reference_date", "knowledge_date", "variable"]
    assert f.unique(keys).height == f.height
    assert f.filter((pl.col("status") == "unavailable") & pl.col("value").is_not_null()).is_empty()
    lineage = f.select(keys + ["canonical_components"]).explode("canonical_components").drop_nulls("canonical_components").rename({"canonical_components": "canonical_id"})
    lineage = lineage.join(a.select("canonical_id", "document_id", "document_type", "filing_version", "filing_date", "start_date", "end_date", "source_sha256", "source_file", "source_csv", "source_row", "exercise_order", "account_code", "statement_type", "consolidated", "currency", "scale", "quality_status"), on="canonical_id", how="left", validate="m:1")
    future = lineage.filter(pl.col("filing_date").is_null() | (pl.col("filing_date") > pl.col("knowledge_date")))
    assert future.is_empty()
    table("transformation_lineage", lineage, csv=False)
    # Every canonical component is also linked to ALL original CSV rows, including duplicates.
    used_ids = lineage["canonical_id"].unique().to_list()
    origins = pl.scan_parquet(str(S / "lineage/*.parquet")).filter(pl.col("canonical_id").is_in(used_ids)).collect()
    table("component_origins", origins, csv=False)
    assert len(set(used_ids) - set(origins["canonical_id"])) == 0
    observations = f.select("company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version", "first_version_missing", "same_day_multiple_documents").unique().sort("company_id", "reference_date")
    table("observations", observations)
    table("quarterly_fundamentals", f.filter(pl.col("variable").str.ends_with("_quarter") | pl.col("variable").is_in(["assets", "equity_total"])), csv=False)
    table("ttm_and_indicators", f.filter(~pl.col("variable").str.ends_with("_quarter") & ~pl.col("variable").is_in(["assets", "equity_total"])), csv=False)
    table("restriction_reasons", f.filter(pl.col("value").is_null()).select("company_id", "reference_date", "variable", "reasons").explode("reasons").group_by("variable", "reasons").agg(pl.len().alias("observations"), pl.col("company_id").n_unique().alias("companies")).sort("variable", "reasons"))
    # Both historical series are explicit. Original-vintage columns are NOT the growth inputs.
    old = f.filter(pl.col("variable").str.ends_with("_ttm")).select("company_id", "reference_date", "variable", "knowledge_date", "value").rename({"knowledge_date": "original_knowledge_date", "value": "original_vintage_value"})
    current = f.filter(pl.col("variable").str.ends_with("_ttm_prior_year_at_current_cutoff")).with_columns(
        pl.col("variable").str.replace("_prior_year_at_current_cutoff", "").alias("variable"),
        pl.col("reference_date").str.to_date().dt.offset_by("-1y").cast(pl.String).alias("historical_reference_date")
    )
    historical = current.join(old, left_on=["company_id", "historical_reference_date", "variable"], right_on=["company_id", "reference_date", "variable"], how="left").with_columns(
        (pl.col("original_knowledge_date") <= pl.col("knowledge_date")).fill_null(False).alias("original_vintage_was_known_at_current_cutoff"))
    table("historical_series_comparison", historical, csv=False)
    gaps = []
    for c in included["company_id"]:
        periods = set(observations.filter(pl.col("company_id") == c)["reference_date"])
        if not periods:
            continue
        lo, hi = min(periods), max(periods)
        for y in range(int(lo[:4]), int(hi[:4]) + 1):
            for m in (3, 6, 9, 12):
                end = date(y, m, calendar.monthrange(y, m)[1]).isoformat()
                if lo <= end <= hi and end not in periods:
                    gaps.append({"company_id": c, "reference_date": end, "reason": "original_document_not_recovered_between_observed_bounds; not necessarily filing failure"})
    table("missing_original_periods", pl.DataFrame(gaps) if gaps else pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "reason": pl.String}))
    no_data = f.group_by("company_id").agg(pl.col("value").is_not_null().sum().alias("available_variable_rows")).join(included.select("company_id", "name"), on="company_id")
    table("companies_variable_coverage", no_data)
    table("companies_without_initial_core", no_data.filter(pl.col("available_variable_rows") == 0))

    # Candidate components only: counts do not certify a financial definition.
    raw = pl.scan_parquet(str(S / "accounting_released/*.parquet"))
    candidate = raw.filter(pl.col("consolidated") & (
        pl.col("account_code").is_in(["1.01.01", "1.01.02", "2.01.04", "2.02.01"]) |
        pl.col("account_name").str.to_lowercase().str.contains("deprecia|amortiza|aquisi.*imobilizado|aquisi.*intang|arrendamento")
    )).group_by("statement_type", "account_code", "account_name").agg(
        pl.col("company_id").n_unique().alias("companies_with_candidate"), pl.len().alias("accounting_candidate_rows")
    ).collect().sort("statement_type", "account_code", "account_name")
    table("advanced_component_candidates", candidate)

    sources = json.loads((R / "sources/access_log.json").read_text(encoding="utf8"))
    by_source = {s["name"]: s for s in sources}
    events = [
        {"case": "WEG split", "company_id": "BR_CVM_005410", "tickers": ["WEGE3"], "source_file": "weg_split_notice.pdf", "announcement_date": "2021-04-27", "record_date": "2021-04-27", "ex_date": "2021-04-28", "payment_or_credit_date": "2021-04-30", "new_shares_per_old": "2", "cash_gross_brl": None, "cash_net_paid_brl": None, "identity_evidence": "CNPJ 84429695000111 in issuer notice; instrument from external reference", "limitation": "single verified event, no complete historical inventory"},
        {"case": "Petrobras JCP", "company_id": "BR_CVM_009512", "tickers": ["PETR3", "PETR4"], "source_file": "petrobras_distributions.html", "announcement_date": "2023-11-09", "record_date": "2023-11-21", "ex_date": None, "payment_or_credit_date": "2024-02-20", "new_shares_per_old": None, "cash_gross_brl": "0.429073", "cash_net_paid_brl": "0.369891", "identity_evidence": "issuer page ON/PN sections; instrument occurrence/ISIN from external reference", "limitation": "record date is NOT ex date; paid net can include corrections; HTML fiscal years 2022-2026 only"},
        {"case": "Petrobras dividend", "company_id": "BR_CVM_009512", "tickers": ["PETR3", "PETR4"], "source_file": "petrobras_distributions.html", "announcement_date": "2023-11-09", "record_date": "2023-11-21", "ex_date": None, "payment_or_credit_date": "2024-03-20", "new_shares_per_old": None, "cash_gross_brl": "0.672182", "cash_net_paid_brl": "0.685050", "identity_evidence": "issuer page ON/PN sections", "limitation": "net paid > declared gross: correction component must be handled explicitly"},
        {"case": "Vale conversion", "company_id": "BR_CVM_004170", "tickers": ["VALE5", "VALE3"], "source_file": "vale_conversion_b3.pdf", "announcement_date": "2017-11-23", "record_date": None, "ex_date": None, "payment_or_credit_date": None, "new_shares_per_old": "0.9342", "cash_gross_brl": None, "cash_net_paid_brl": None, "identity_evidence": "B3 circular explicitly names VALE5 and VALE3; external reference/quotes supply ISIN", "limitation": "circular has distinct settlement dates by contract; do not equate 29 Nov securities-lending migration with cash-market effect; fractions auction cash missing"},
    ]
    for e in events:
        e["source_sha256"] = by_source[e["source_file"]]["sha256"]
        e["source_url"] = by_source[e["source_file"]]["url"]
        e["verification"] = "official_document_read; manual_diagnostic_not_production_adjustment"
    table("adjustment_pilot_events", pl.DataFrame(events, infer_schema_length=None))
    ids = {e["company_id"] for e in events}
    coverage = []
    for c in included.select("company_id", "name").to_dicts():
        tested = c["company_id"] in ids
        coverage.append(c | {"consultation_status": "consulted_events_found" if tested else "not_consulted", "historical_2011_2025_status": "insufficient_coverage" if tested else "not_consulted", "b3_json_access": "source_unavailable_empty_200" if tested else "not_consulted", "complete_for_returns": False})
    table("adjustment_source_coverage", pl.DataFrame(coverage))
    instruments = pl.read_parquet(S / "instruments_reference.parquet").filter(pl.col("internal_company_id").is_in(list(ids)))
    table("adjustment_pilot_instruments", instruments)
    windows = [("2021", ["WEGE3"], "2021-04-20", "2021-05-05"), ("2017", ["VALE3", "VALE5"], "2017-11-17", "2017-12-01"), ("2023", ["PETR3", "PETR4"], "2023-11-17", "2023-11-27")]
    quotes = []
    for year, tickers, start, end in windows:
        q = pl.read_parquet(S / "prices_released" / ("b3_" + year + ".parquet")).filter(pl.col("ticker").is_in(tickers) & pl.col("date").cast(pl.String).is_between(pl.lit(start), pl.lit(end)))
        quotes.append(q)
    table("adjustment_pilot_raw_quote_windows", pl.concat(quotes, how="diagonal_relaxed"))

    baseline = json.loads((S / "delivery_manifest.json").read_text(encoding="utf8"))
    checks = [{"path": str(S / rel), "expected_sha256": h, "actual_sha256": compute_file_sha256(S / rel)} for rel, h in baseline["files_sha256"].items()]
    for c in checks:
        c["unchanged"] = c["expected_sha256"] == c["actual_sha256"]
    table("round5_preservation", pl.DataFrame(checks))
    assert all(c["unchanged"] for c in checks)
    # Earlier-round preservation already stores the original raw/Excel fingerprints.
    prior = pl.read_parquet(S / "prior_data_preservation.parquet")
    dump(R / "prior_preservation_schema.json", {"columns": prior.columns, "note": "Round5 evidence retained; no raw or Excel writes in round6"})
    stats = {"companies_input": included.height, "companies_with_any_core_value": no_data.filter(pl.col("available_variable_rows") > 0).height,
             "stored_documents": d.height, "company_period_observations": observations.height, "variable_rows": f.height,
             "first_delivery_missing_observations": observations.filter(pl.col("first_version_missing")).height,
             "multiple_versions_per_document_period": d.group_by("company_id", "reference_date", "document_type").len().filter(pl.col("len") > 1).height,
             "same_day_multiple_documents_observations": observations.filter(pl.col("same_day_multiple_documents")).height,
             "missing_original_periods_between_bounds": len(gaps), "future_components": future.height,
             "lineage_edges": lineage.height, "original_csv_links": origins.height,
             "round5_files_verified_unchanged": len(checks), "adjustment_companies_consulted": len(ids),
             "observations_receipt_after_2025": observations.filter(pl.col("knowledge_date") > "2025-12-31").height,
             "receipt_max": observations["knowledge_date"].max(), "run_completed_at": datetime.now(timezone.utc).isoformat()}
    dump(R / "validation_summary.json", stats)
    print(json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
