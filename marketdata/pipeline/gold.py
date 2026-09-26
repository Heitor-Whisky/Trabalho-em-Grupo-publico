"""Auditable annual and standalone metrics with explicit null propagation."""

import json
import unicodedata
from pathlib import Path
import polars as pl
import yaml
from marketdata.config import load_config
from marketdata.analytics.statements import select_periods
from marketdata.utils.files import atomic_write_parquet


def mapping_path(config=None):
    if config is not None:
        local = config.storage.base_dir.parent / "config" / "account_mappings.yaml"
        if local.exists():
            return local
    return Path(__file__).parents[1] / "resources" / "account_mappings.yaml"


def text_key(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", str(value)).lower()
        if not unicodedata.combining(c)
    )


def evaluate_formula(formula, values):
    """Evaluate only named metrics, addition/subtraction and abs; unknown inputs stay null."""
    import ast

    tree = ast.parse(formula, mode="eval")

    def visit(node):
        if isinstance(node, ast.Name):
            return values.get(node.id)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            left, right = visit(node.left), visit(node.right)
            return (
                None
                if left is None or right is None
                else left + right if isinstance(node.op, ast.Add) else left - right
            )
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "abs"
            and len(node.args) == 1
            and not node.keywords
        ):
            value = visit(node.args[0])
            return None if value is None else abs(value)
        raise ValueError("Unsupported financial formula: " + formula)

    return visit(tree.body)


def build_metrics(df, mappings):
    if df.is_empty():
        return df
    rules = {
        n: r
        for section in [
            "income_statement",
            "balance_sheet_assets",
            "balance_sheet_liabilities",
            "cash_flow",
        ]
        for n, r in mappings.get(section, {}).items()
    }
    codes = {c for r in rules.values() for c in r.get("priority_codes", [])} | {
        "2.07",
        "2.08",
    }
    candidates = df.filter(
        pl.col("account_code").is_in(list(codes))
        | (
            pl.col("statement_type").str.starts_with("DFC")
            & pl.col("account_code").str.starts_with("6.02.")
        )
    )
    records = []
    for group in candidates.partition_by(
        ["company_id", "reference_date", "period_type", "consolidated"],
        maintain_order=True,
    ):
        rows = group.to_dicts()
        first = rows[0]
        bank = any(
            r["account_code"] == "3.05"
            and "antes dos tributos" in text_key(r["account_name"])
            for r in rows
        )
        out = {
            k: first.get(k)
            for k in [
                "company_id",
                "cnpj",
                "cd_cvm",
                "reference_date",
                "fiscal_year",
                "quarter",
                "period_type",
                "consolidated",
            ]
        }
        out["financial_profile"] = "financial_institution" if bank else "non_financial"
        out["filing_date"] = (
            max(
                (
                    r.get("availability_date") or r.get("filing_date") or ""
                    for r in rows
                ),
                default="",
            )
            or None
        )
        lineage = {}
        for name, rule in rules.items():
            targets = rule.get("priority_codes", [])
            patterns = [text_key(p) for p in rule.get("name_patterns", [])]
            eligible = [
                r
                for r in rows
                if r["account_code"] in targets
                and (
                    not patterns
                    or any(p in text_key(r["account_name"]) for p in patterns)
                )
            ]
            if name == "equity":
                eligible = [
                    r
                    for r in rows
                    if r["statement_type"] == "BPP"
                    and len(r["account_code"]) == 4
                    and "patrimonio liquido" in text_key(r["account_name"])
                ]
            if name == "capex":
                eligible = [
                    r
                    for r in rows
                    if r["statement_type"].startswith("DFC")
                    and r["account_code"].startswith("6.02.")
                    and any(p in text_key(r["account_name"]) for p in patterns)
                ]
            if bank and name in [
                "ebit",
                "short_term_debt",
                "long_term_debt",
                "current_assets",
                "current_liabilities",
                "non_current_liabilities",
            ]:
                eligible = []
            if any(r["statement_type"] == "DFC_MI" for r in eligible):
                eligible = [r for r in eligible if r["statement_type"] == "DFC_MI"]
            eligible.sort(
                key=lambda r: (
                    (
                        targets.index(r["account_code"])
                        if r["account_code"] in targets
                        else len(targets)
                    ),
                    r["account_code"],
                )
            )
            if name == "capex":
                eligible = [
                    r
                    for r in eligible
                    if not any(
                        r["account_code"].startswith(p["account_code"] + ".")
                        for p in eligible
                    )
                ]
            else:
                eligible = eligible[:1]
            values = [r.get("selected_value") for r in eligible]
            out[name] = (
                sum(values) if values and all(v is not None for v in values) else None
            )
            lineage[name] = [
                {
                    k: r.get(k)
                    for k in [
                        "account_code",
                        "account_name",
                        "source_file",
                        "source_csv",
                        "source_row",
                        "source_sha256",
                        "value",
                        "value_normalized",
                        "selected_value",
                        "reported_quarter_origin",
                        "filing_version",
                        "filing_date",
                        "start_date",
                        "end_date",
                        "unit",
                        "transformation",
                        "prev_end",
                        "prev_source_file",
                        "prev_version",
                        "prev_source_row",
                        "prev_source_sha256",
                    ]
                }
                for r in eligible
            ]
        for name, rule in mappings.get("derived_formulas", {}).items():
            out[name] = evaluate_formula(rule["formula"], out)
        out["assumed_tax_rate"] = mappings.get("assumptions", {}).get("tax_rate", 0.34)
        out["ebitda"] = None
        out["methodology_version"] = mappings["version"]
        out["lineage_json"] = json.dumps(lineage, ensure_ascii=False)
        records.append(out)
    return pl.DataFrame(
        records,
        infer_schema_length=None,
        schema_overrides={
            n: pl.Float64
            for n in list(rules)
            + list(mappings.get("derived_formulas", {}))
            + ["ebitda", "assumed_tax_rate"]
        },
    ).sort(["company_id", "reference_date", "period_type"])


class GoldPipeline:
    def __init__(self, config=None):
        self.config = config or load_config()
        self.mapping_file = mapping_path(self.config)

    def _load_mappings(self):
        with self.mapping_file.open(encoding="utf-8") as f:
            return yaml.safe_load(f)

    def build_quarterly_financials(self):
        source = self.config.storage.silver_dir / "financial_statements.parquet"
        out = self.config.storage.gold_dir / "financial_statements_quarterly.parquet"
        select_periods(source, "quarterly", destination=out)
        return out

    def build_fundamentals(self):
        mappings = self._load_mappings()
        rules = {
            n: r
            for section in [
                "income_statement",
                "balance_sheet_assets",
                "balance_sheet_liabilities",
                "cash_flow",
            ]
            for n, r in mappings.get(section, {}).items()
        }
        codes = {c for r in rules.values() for c in r.get("priority_codes", [])} | {
            "2.07",
            "2.08",
        }
        df = (
            pl.scan_parquet(
                self.config.storage.silver_dir / "financial_statements.parquet"
            )
            .filter(
                pl.col("filing_version")
                == pl.col("filing_version")
                .max()
                .over(["company_id", "reference_date", "period_type"])
            )
            .with_columns(
                (pl.col("value_conflict") & (pl.col("exercise_order") == "ÚLTIMO"))
                .any()
                .over(
                    [
                        "company_id",
                        "reference_date",
                        "statement_type",
                        "consolidated",
                        "period_type",
                        "filing_version",
                    ]
                )
                .alias("value_conflict")
            )
            .filter(
                pl.col("account_code").is_in(list(codes))
                | pl.col("account_code").str.starts_with("6.02.")
            )
            .collect(engine="streaming")
        )
        frames = []
        for frequency in ["annual", "quarterly"]:
            periods = select_periods(df, frequency)
            if not periods.is_empty():
                frames.append(
                    build_metrics(
                        periods.with_columns(
                            pl.lit(frequency.upper()).alias("period_type")
                        ),
                        self._load_mappings(),
                    )
                )
        result = pl.concat(frames, how="diagonal_relaxed") if frames else pl.DataFrame()
        if not result.is_empty():
            result = result.sort("consolidated", descending=True).unique(
                ["company_id", "reference_date", "period_type"], keep="first"
            )
            sec = self.config.storage.silver_dir / "securities.parquet"
            if sec.exists():
                aliases = (
                    pl.read_parquet(sec)
                    .filter(pl.col("company_id").is_not_null())
                    .group_by("company_id")
                    .agg(pl.col("ticker").sort().first())
                )
                result = result.join(aliases, on="company_id", how="left")
            else:
                result = result.with_columns(
                    pl.lit(None, dtype=pl.String).alias("ticker")
                )
        out = self.config.storage.gold_dir / "fundamentals.parquet"
        atomic_write_parquet(out, result)
        return out

    def run_all(self):
        self.build_quarterly_financials()
        self.build_fundamentals()
