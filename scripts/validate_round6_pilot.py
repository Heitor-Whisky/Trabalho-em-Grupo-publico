"""Small real-source validation, deliberately independent of the quarterly engine."""
from collections import defaultdict
import csv
from decimal import Decimal
import io
import json
import re
from pathlib import Path
import sys
import zipfile
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from marketdata.utils.files import compute_file_sha256


ROOT = Path("data/research/round6")


def main():
    output = pl.read_parquet(ROOT / "pilot_fundamentals.parquet")
    sample = output.filter(
        ((pl.col("company_id") == "BR_CVM_009512") & pl.col("reference_date").str.starts_with("2023")) |
        ((pl.col("company_id") == "BR_CVM_005410") & pl.col("reference_date").str.starts_with("2021")) |
        ((pl.col("company_id") == "BR_CVM_020125") & (pl.col("reference_date") == "2023-12-31")) |
        ((pl.col("company_id") == "BR_CVM_024392") & pl.col("reference_date").str.starts_with("2023"))
    )
    ids = sample["canonical_components"].explode().drop_nulls().unique().to_list()
    accounts = pl.read_parquet(ROOT / "candidate_accounts.parquet").filter(pl.col("canonical_id").is_in(ids))
    by_id = {r["canonical_id"]: r for r in accounts.to_dicts()}
    needs = defaultdict(dict)
    for r in by_id.values():
        if r["source_row"] is not None:
            needs[(r["source_file"], r["source_csv"])][r["source_row"]] = r
    unresolved = [r["canonical_id"] for r in by_id.values() if r["source_row"] is None]
    if unresolved:
        origins = pl.scan_parquet("data/research/round5/lineage/*.parquet").filter(pl.col("canonical_id").is_in(unresolved)).collect()
        for origin in origins.to_dicts():
            r = by_id[origin["canonical_id"]] | origin
            needs[(r["source_file"], r["source_csv"])][r["source_row"]] = r
    manifest = json.loads(Path("data/research/round3/manifest.json").read_text(encoding="utf8"))
    files = {v["name"]: v for v in manifest["files"].values()}
    sources, raw_values = [], {}
    for (archive, member), required in needs.items():
        src = files[archive]
        path = Path(src["path"])
        assert compute_file_sha256(path) == src["sha256"]
        with zipfile.ZipFile(path) as z:
            text = io.TextIOWrapper(z.open(member), encoding="latin1", newline="")
            reader = csv.DictReader(text, delimiter=";")
            for line, raw in enumerate(reader, 2):
                if line not in required:
                    continue
                r = required[line]
                value = Decimal(raw["VL_CONTA"].replace(",", "."))
                assert raw["CD_CONTA"] == r["account_code"]
                assert raw["DT_FIM_EXERC"] == r["end_date"]
                assert re.sub(r"\D", "", raw["CNPJ_CIA"]) == re.sub(r"\D", "", r["cnpj"])
                assert int(raw["CD_CVM"]) == int(r["cd_cvm"])
                normalized = value * (1000 if raw["ESCALA_MOEDA"] == "MIL" else 1)
                if r["quality_status"] == "available":
                    assert value == r["value_original_canonical"]
                    assert normalized == r["analytic_value"]
                    raw_values[r["canonical_id"]] = normalized
                else:
                    assert r["analytic_value"] is None
                sources.append({"canonical_id": r["canonical_id"], "archive": archive, "archive_sha256": src["sha256"], "csv": member,
                    "row": line, "company_id": r["company_id"], "account_code": raw["CD_CONTA"], "reference_date": raw["DT_REFER"],
                    "period_start": raw.get("DT_INI_EXERC"), "period_end": raw["DT_FIM_EXERC"], "version": raw["VERSAO"],
                    "value_original": str(value), "scale": raw["ESCALA_MOEDA"], "value_brl": str(normalized), "passed": True})

    def evaluate(tree):
        method = tree.get("method")
        if method == "reported":
            vals = [raw_values[x] for x in tree["equivalent_candidates"]]
            assert len(set(vals)) == 1
            return vals[0]
        if "weights" in tree:
            return sum((evaluate(t) * w for t, w in zip(tree["inputs"], tree["weights"])), Decimal(0))
        if method == "mean":
            return sum((evaluate(t) for t in tree["inputs"]), Decimal(0)) / 2
        if "numerator" in tree:
            v = evaluate(tree["numerator"]) / evaluate(tree["denominator"])
            return v - 1 if method.endswith("-1") else v
        raise AssertionError(tree)

    calculations = []
    for r in sample.to_dicts():
        if r["value"] is not None:
            actual = evaluate(json.loads(r["calculation_json"]))
            assert actual == Decimal(r["value_decimal"])
            calculations.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "variable": r["variable"],
                                 "value_recomputed_from_csv": str(actual), "value_exported": r["value_decimal"], "passed": True})
    for r in output.to_dicts():
        for origin in r["canonical_components"]:
            if origin in by_id:
                assert by_id[origin]["filing_date"] <= r["knowledge_date"]
    for name, rows in [("pilot_original_csv_checks", sources), ("pilot_independent_calculations", calculations)]:
        pl.DataFrame(rows).write_parquet(ROOT / (name + ".parquet"))
        pl.DataFrame(rows).write_csv(ROOT / (name + ".csv"))
    result = {"original_csv_rows_checked": len(sources), "independent_calculations_checked": len(calculations),
              "all_passed": True, "scope": "local official CSVs, no downloads", "restrictions_observed": sample.filter(pl.col("value").is_null()).height}
    (ROOT / "pilot_validation.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
