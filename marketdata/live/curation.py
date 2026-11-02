"""The curation queue of a live release: what a person looks at before trusting a row nobody reviewed.

Every v17 row went through rules written by hand: the scope policy, the control rules, the scale explanations, the comparability alerts. A live release brings documents nobody reviewed, so
its new keys are pending by definition (linha_nova), and detectors point at the documents most likely to need a rule. Each detector comes from a real case:
- escala_declarada_contraditoria: the engine's own guard (normalized_dimensions.declared_scale_suspects, D14) on the windows of the new documents. Springer ITR 1T20.
- escala_suspeita: a row of the quality gate's suspected scale that the explanation file does not cover.
- transicao_de_escala: a scale transition of the quality gate into a new document.
- comparativo_consolidado_zerado: the consolidated comparative of the income statement all zero while the individual one is not. TIM ITR 1T21 to 3T21 (varrer_comparativos_zerados_v16.py).
- consolidado_igual_individual: consolidated revenue of the current period equal to the individual one while the comparative differs. Smart Fit ITR 2T26, version 1.
- quebra_fco: a cash-flow statement by the other method than the company's previous document. The FCO presentation alerts of v17.
A finding is a question for a person, not a correction: the queue changes no value.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.analytics.normalized_dimensions import declared_scale_suspects

KEY = ["company_id", "reference_date"]
COLUMNS = {"company_id": pl.String, "reference_date": pl.String, "document_id": pl.String, "detector": pl.String, "detalhe": pl.String}
REVENUE = "3.01"
COMPARATIVE_TOLERANCE = 0.005  # the B3 tolerance of the same rule: 0.5%
CASH_FLOW = {"DFC_MD": "direto", "DFC_MI": "indireto"}
ACCOUNT_COLUMNS = ["company_id", "document_id", "document_key", "document_type", "reference_date", "statement_type", "consolidated", "currency", "scale", "account_code", "start_date", "end_date",
                   "exercise_order", "equity_column", "quality_status", "analytic_value"]


def _rows(frame: pl.DataFrame, detector: str, detail) -> pl.DataFrame:
    """Queue rows: ``detail`` is an expression or a constant text."""
    detail = detail if isinstance(detail, pl.Expr) else pl.lit(detail)
    return frame.select(pl.col("company_id"), pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("document_id").cast(pl.String),
                        pl.lit(detector).alias("detector"), detail.cast(pl.String).alias("detalhe"))


def empty() -> pl.DataFrame:
    return pl.DataFrame(schema=COLUMNS)


def new_documents(run_documents: Path, previous_documents: Path) -> pl.DataFrame:
    """Documents of the run that the previous release did not have, by document key: a new version is a new document."""
    now = pl.read_parquet(run_documents, columns=["document_key", "document_id", "company_id", "document_type", "reference_date", "filing_date"])
    return now.join(pl.read_parquet(previous_documents, columns=["document_key"]), on="document_key", how="anti").with_columns(pl.col("document_id").cast(pl.String))


def zeroed_comparatives(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """Income-statement comparative windows whose consolidated block is all zero while the individual block of the same document and window is not."""
    keys = ["company_id", "document_id", "reference_date", "start_date", "end_date"]
    rows = accounts.filter((pl.col("statement_type") == "DRE") & (pl.col("exercise_order") == "PENÚLTIMO") & pl.col("document_id").is_in(documents["document_id"].to_list()))
    by = rows.group_by(keys + ["consolidated"]).agg((pl.col("analytic_value").cast(pl.Float64).abs() > 0).sum().alias("nao_zero"))
    zero = by.filter(pl.col("consolidated") & (pl.col("nao_zero") == 0)).select(keys)
    filled = by.filter(~pl.col("consolidated") & (pl.col("nao_zero") > 0)).select(keys)
    found = zero.join(filled, on=keys, how="semi", nulls_equal=True).unique(["company_id", "document_id"]).sort(keys)
    return _rows(found, "comparativo_consolidado_zerado", pl.format("janela {} a {}: consolidado todo zero, individual não", "start_date", "end_date"))


def consolidated_equal_to_individual(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """Documents whose consolidated revenue of a current window equals the individual one while the comparative windows differ by more than the tolerance."""
    revenue = (accounts.filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == REVENUE) & pl.col("document_id").is_in(documents["document_id"].to_list()))
               .with_columns(pl.col("analytic_value").cast(pl.Float64)))
    sides = (revenue.group_by("company_id", "document_id", "reference_date", "exercise_order", "start_date", "end_date")
             .agg(pl.col("analytic_value").filter(pl.col("consolidated")).first().alias("consolidado"), pl.col("analytic_value").filter(~pl.col("consolidated")).first().alias("individual"))
             .drop_nulls(["consolidado", "individual"]))
    equal = sides.filter((pl.col("exercise_order") == "ÚLTIMO") & (pl.col("consolidado") == pl.col("individual")) & (pl.col("consolidado") != 0))
    apart = sides.filter((pl.col("exercise_order") == "PENÚLTIMO") & ((pl.col("consolidado") - pl.col("individual")).abs() > COMPARATIVE_TOLERANCE * pl.col("individual").abs()))
    found = equal.join(apart.select("document_id", pl.col("consolidado").alias("comparativo_consolidado"), pl.col("individual").alias("comparativo_individual")), on="document_id").unique("document_id")
    return _rows(found.sort("company_id", "document_id"), "consolidado_igual_individual",
                 pl.format("receita do período {} nos dois escopos; comparativo {} consolidado e {} individual", "consolidado", "comparativo_consolidado", "comparativo_individual"))


def cash_flow_breaks(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """New documents whose cash-flow statement uses the other method than the company's latest earlier document of the same scope."""
    methods = (accounts.filter(pl.col("statement_type").is_in(list(CASH_FLOW))).select("company_id", "document_id", "reference_date", "consolidated", "statement_type").unique()
               .sort("company_id", "consolidated", "reference_date", "document_id"))
    methods = methods.with_columns(pl.col("statement_type").shift(1).over("company_id", "consolidated").alias("anterior"))
    found = methods.filter(pl.col("document_id").is_in(documents["document_id"].to_list()) & pl.col("anterior").is_not_null() & (pl.col("anterior") != pl.col("statement_type")))
    return _rows(found.unique("document_id").sort("company_id", "document_id"), "quebra_fco",
                 pl.format("{} depois de {} (consolidado: {})", pl.col("statement_type").replace(CASH_FLOW), pl.col("anterior").replace(CASH_FLOW), "consolidated"))


def scale_contradictions(accounts: pl.DataFrame, documents: pl.DataFrame, settings: dict) -> pl.DataFrame:
    """The engine's declared-scale guard over the windows the new documents publish, among every document of the company that publishes them, by scope and currency."""
    new = set(documents["document_id"].to_list())
    found = []
    for (company, consolidated, currency), group in accounts.filter(pl.col("company_id").is_in(documents["company_id"].unique().to_list())).group_by("company_id", "consolidated", "currency"):
        windows = group.filter(pl.col("document_id").is_in(sorted(new))).select("start_date", "end_date").unique()
        rows = group.join(windows, on=["start_date", "end_date"], how="semi", nulls_equal=True).to_dicts()  # a balance sheet has no start date
        for document, evidence in declared_scale_suspects(rows, settings).items():
            hit = next((r for r in rows if r["document_key"] == document), None)
            if hit and hit["document_id"] in new:
                found.append({"company_id": company, "reference_date": hit["reference_date"], "document_id": hit["document_id"],
                              "detalhe": json.dumps({"escala_declarada": evidence.get("declared_scale"), "contrariada_por": evidence.get("contradicted_by")}, default=str, ensure_ascii=False)})
    frame = pl.DataFrame(found, schema={"company_id": pl.String, "reference_date": pl.String, "document_id": pl.String, "detalhe": pl.String})
    return _rows(frame.unique("document_id").sort("company_id", "document_id"), "escala_declarada_contraditoria", pl.col("detalhe"))


def quality_findings(quality: Path, explanations: Path, documents: pl.DataFrame) -> pl.DataFrame:
    """Suspected scale without an explanation, and scale transitions into a new document, from the quality gate the release ran."""
    parts = []
    suspect = quality / "painel_escala_suspeita.parquet"
    if suspect.exists():
        rows = pl.read_parquet(suspect).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
        noted = pl.read_csv(explanations, infer_schema_length=0).select(KEY)
        rows = rows.join(noted, on=KEY, how="anti").rename({"observation_document": "document_id"})
        parts.append(_rows(rows, "escala_suspeita", pl.format("ativo {} contra mediana {} da companhia", "assets", "company_median_assets")))
    transitions = quality / "painel_escala_transicoes.parquet"
    if transitions.exists():
        rows = pl.read_parquet(transitions).with_columns(pl.col("document_id").cast(pl.String)).join(documents.select("document_id", "reference_date"), on="document_id")
        parts.append(_rows(rows, "transicao_de_escala", pl.format("de {} ({}), evidência: {}", "prior_document_id", "status", "evidence")))
    return pl.concat(parts) if parts else empty()


def queue(run, staging: Path, changed: list, new_keys: pl.DataFrame, previous_documents: Path, explanations: Path) -> pl.DataFrame:
    """The queue of a release built from ``run`` in ``staging``."""
    pit = json.loads(run.config("run_pit").read_text("utf8"))
    documents = new_documents(Path(pit["documents"]), previous_documents)
    current = next(stage["accounts"] for stage in pit["stages"] if stage["name"] == "current")
    accounts = (pl.scan_parquet(current).filter(pl.col("company_id").is_in(documents["company_id"].unique().to_list())).select(ACCOUNT_COLUMNS).collect()
                .with_columns(pl.col("document_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
    settings = json.loads(Path(pit["comparability_policy"]).read_text("utf8")).get("declared_scale_guard")
    panel = pl.read_parquet(staging / "painel_fundamentos.parquet", columns=[*KEY, "observation_document"]).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    rows = new_keys.join(panel, on=KEY, how="left").rename({"observation_document": "document_id"})
    parts = [_rows(rows, "linha_nova", "chave nova, sem regra feita à mão"), quality_findings(staging / "qualidade", explanations, documents),
             zeroed_comparatives(accounts, documents), consolidated_equal_to_individual(accounts, documents), cash_flow_breaks(accounts, documents)]
    if settings:
        parts.append(scale_contradictions(accounts, documents, settings))
    found = pl.concat([p.select(list(COLUMNS)).cast(COLUMNS) for p in parts])
    outside = found.filter(~pl.col("company_id").is_in(changed) & (pl.col("detector") != "escala_suspeita"))
    if outside.height:
        raise ValueError(f"achado de curadoria em companhia sem entrada nova: {outside.head(3).rows()}")
    return found.sort("company_id", "reference_date", "detector", "document_id")
