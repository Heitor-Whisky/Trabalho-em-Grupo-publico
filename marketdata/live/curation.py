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

State between releases (carry): the person's decision on each finding goes in versionado/live/curadoria_decisoes.json (DECISIONS, read by load_decisions), keyed by company, reference
date, document and detector, never by the detail text. The queue of a release is the new findings plus the previous release's findings nobody decided, under the rules below
(decided by the researcher on 2026-12-05); each row says its state (estado) and the release where it first appeared (desde). The published queues are never rewritten: a decision counts
from the next release on.
"""
import json
from datetime import date
from pathlib import Path
from typing import Optional, Union

import polars as pl

from marketdata.analytics.normalized_dimensions import declared_scale_suspects

# The rules of the carry, decided by the researcher on 2026-12-05, the same for every company. Changing the answer is changing the constant; tests/test_live_curation.py covers both values.
# (i) A new key (linha_nova) does not pass to the next release: the base's curadoria_pendente mark already carries it, key by key, against the v17 (base.row_flags).
LINHA_NOVA_PASSA_ADIANTE = False
# (ii) A finding ends by itself when its document leaves the release's entries: versoes_fora took it out, or a later version of the same statement (company, document type and
# reference date, higher filing_version) is in the run's documents. The run's document list only grows, so the replaced version is still listed: the later version is what ends it.
# The question was about that document.
ENCERRA_QUANDO_DOCUMENTO_SAI = True
# (iii) escala_suspeita reads the whole panel and comes back in every release: once decided in the registry it leaves the queue. With False it stays, showing the decided state.
ESCALA_REVISADA_SAI_DA_FILA = True
# (iv) Detectors that read the whole panel again in every release are not carried: not finding a row again means the condition ended (an explanation in scale_explanations, or the
# value changed), and a carried copy would come back pending, or twice when the row's document changed. Their current findings are always this release's own.
DETECTORES_DE_PAINEL_INTEIRO = ("escala_suspeita",)

KEY = ["company_id", "reference_date"]
COLUMNS = {"company_id": pl.String, "reference_date": pl.String, "document_id": pl.String, "detector": pl.String, "detalhe": pl.String}
FINDING = ["company_id", "reference_date", "document_id", "detector"]  # the stable key of a finding: the detail is not part of it
STATES = ("pendente", "revisado_sem_mudanca", "regra")
DECIDED = ("revisado_sem_mudanca", "regra")
QUEUE_COLUMNS = COLUMNS | {"estado": pl.String, "desde": pl.String}
DECISIONS = Path("versionado/live/curadoria_decisoes.json")
RULES = Path("versionado/live/regras_curadas.json")
DECISION_FIELDS = (*FINDING, "estado", "data", "release", "motivo", "prova")
DETECTORS = ("linha_nova", "escala_declarada_contraditoria", "escala_suspeita", "transicao_de_escala", "comparativo_consolidado_zerado", "consolidado_igual_individual", "quebra_fco")
DOCUMENT_COLUMNS = ["document_id", "company_id", "document_type", "reference_date", "filing_version"]  # what carry reads of the run's documents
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


def _first(frame: pl.DataFrame, by: list, order: list) -> pl.DataFrame:
    """One row per ``by``, always the same one: the first after sorting by ``order``, so the detail does not change between two runs of the same inputs."""
    return frame.sort(order, nulls_last=True).unique(by, keep="first", maintain_order=True)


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
    found = _first(zero.join(filled, on=keys, how="semi", nulls_equal=True), ["company_id", "document_id"], keys)
    return _rows(found, "comparativo_consolidado_zerado", pl.format("janela {} a {}: consolidado todo zero, individual não", "start_date", "end_date"))


def _year_before(day: pl.Expr) -> pl.Expr:
    """The same day one year earlier, with a month end going to the month end: 2025-02-28 to 2024-02-29, as a fiscal year that closes in February after a leap year compares.
    The same rule for every date: a day that is not the last of its month just moves one year (offset_by clamps 2024-02-29 to 2023-02-28, itself a month end)."""
    earlier = day.dt.offset_by("-1y")
    return pl.when(day == day.dt.month_end()).then(earlier.dt.month_end()).otherwise(earlier)


def consolidated_equal_to_individual(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """Documents whose consolidated revenue of a current window equals the individual one while the comparative windows differ by more than the tolerance."""
    revenue = (accounts.filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == REVENUE) & pl.col("document_id").is_in(documents["document_id"].to_list()))
               .with_columns(pl.col("analytic_value").cast(pl.Float64)))
    sides = (revenue.group_by("company_id", "document_id", "reference_date", "exercise_order", "start_date", "end_date")
             .agg(pl.col("analytic_value").filter(pl.col("consolidated")).first().alias("consolidado"), pl.col("analytic_value").filter(~pl.col("consolidated")).first().alias("individual"))
             .drop_nulls(["consolidado", "individual"]))
    equal = sides.filter((pl.col("exercise_order") == "ÚLTIMO") & (pl.col("consolidado") == pl.col("individual")) & (pl.col("consolidado") != 0))
    apart = sides.filter((pl.col("exercise_order") == "PENÚLTIMO") & ((pl.col("consolidado") - pl.col("individual")).abs() > COMPARATIVE_TOLERANCE * pl.col("individual").abs()))
    # the comparative of a current window is the same window one year earlier, in the same document (Nexpe: the quarter and the year to date are two windows)
    year_before = {f"_{side}": _year_before(pl.col(side).cast(pl.String).str.slice(0, 10).str.to_date()) for side in ("start_date", "end_date")}
    comparative = apart.select("document_id", pl.col("start_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_start_date"),
                               pl.col("end_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_end_date"),
                               pl.col("consolidado").alias("comparativo_consolidado"), pl.col("individual").alias("comparativo_individual"))
    found = equal.with_columns(**year_before).join(comparative, on=["document_id", "_start_date", "_end_date"], nulls_equal=True)
    found = _first(found, ["document_id"], ["company_id", "document_id", "end_date", "start_date"])
    return _rows(found.sort("company_id", "document_id"), "consolidado_igual_individual",
                 pl.format("receita do período {} nos dois escopos; comparativo {} consolidado e {} individual", "consolidado", "comparativo_consolidado", "comparativo_individual"))


def cash_flow_breaks(accounts: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame:
    """New documents whose cash-flow statement uses the other method than the company's latest earlier document of the same scope."""
    methods = (accounts.filter(pl.col("statement_type").is_in(list(CASH_FLOW))).select("company_id", "document_id", "reference_date", "consolidated", "statement_type").unique()
               .sort("company_id", "consolidated", "reference_date", "document_id"))
    methods = methods.with_columns(pl.col("statement_type").shift(1).over("company_id", "consolidated").alias("anterior"))
    found = methods.filter(pl.col("document_id").is_in(documents["document_id"].to_list()) & pl.col("anterior").is_not_null() & (pl.col("anterior") != pl.col("statement_type")))
    return _rows(_first(found, ["document_id"], ["company_id", "document_id", "consolidated"]), "quebra_fco",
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
    return _rows(_first(frame, ["document_id"], ["company_id", "document_id", "detalhe"]), "escala_declarada_contraditoria", pl.col("detalhe"))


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


def queue(run, staging: Path, changed: list, new_keys: pl.DataFrame, previous_documents: Path, explanations: Path, previous_queue: Optional[Path] = None,
          decisions: Optional[pl.DataFrame] = None, label: Optional[str] = None, previous_name: Optional[str] = None, receipt: Optional[dict] = None) -> pl.DataFrame:
    """The queue of a release ``label`` built from ``run`` in ``staging``: the new findings, and those of ``previous_queue`` that ``carry`` keeps, under the registry ``decisions``."""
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
    outside = found.filter(~pl.col("company_id").is_in(changed) & (pl.col("detector") != "escala_suspeita"))  # only the new findings: a carried one is exempt
    if outside.height:
        raise ValueError(f"achado de curadoria em companhia sem entrada nova: {outside.head(3).rows()}")
    previous = pl.read_parquet(previous_queue) if previous_queue is not None and Path(previous_queue).exists() else None
    run_documents = pl.read_parquet(pit["documents"], columns=DOCUMENT_COLUMNS)
    return carry(found, previous, decisions, run_documents, label or "", previous_name or "", receipt)


def load_decisions(path: Union[Path, str] = DECISIONS, rules: Union[Path, str] = RULES) -> pl.DataFrame:
    """The registry of decisions, checked: every field (document_id may be empty, for a finding without one), a known state and detector, ISO dates (AAAA-MM-DD), one decision per finding, and a rule (estado=regra) whose ``prova``
    is a rule_id of ``rules``. A missing file is an empty registry. A decision that matches no finding is not an error here: carry lists it in the receipt."""
    path = Path(path)
    schema = dict.fromkeys(DECISION_FIELDS, pl.String)
    if not path.exists():
        return pl.DataFrame(schema=schema)
    entries = json.loads(path.read_text("utf8")).get("decisoes", [])
    problems = []
    for number, entry in enumerate(entries):
        # document_id may be empty: the decision then matches only a finding without document_id (escala_suspeita with no observation_document), never one that has it
        missing = [f for f in DECISION_FIELDS if entry.get(f) in (None, "") and f != "document_id" and not (f == "prova" and entry.get("estado") == "pendente")]
        if missing:
            problems.append(f"decisão {number}: faltam {missing}")
        if entry.get("estado") not in STATES:
            problems.append(f"decisão {number}: estado {entry.get('estado')!r} fora de {list(STATES)}")
        if entry.get("detector") not in (None, "") and entry.get("detector") not in DETECTORS:
            problems.append(f"decisão {number}: detector {entry.get('detector')!r} fora de {list(DETECTORS)}")
        for field in ("reference_date", "data"):
            if entry.get(field) not in (None, "") and not _iso_date(entry.get(field)):
                problems.append(f"decisão {number}: {field} {entry.get(field)!r} não é data AAAA-MM-DD")
    frame = pl.DataFrame([{f: None if e.get(f) in (None, "") else str(e.get(f)) for f in DECISION_FIELDS} for e in entries], schema=schema)  # empty is null: the key joins with nulls_equal
    repeated = frame.filter(pl.struct(FINDING).is_duplicated())
    if repeated.height:
        problems.append(f"achado com mais de uma decisão: {repeated.select(FINDING).unique().head(3).rows()}")
    ruled = frame.filter(pl.col("estado") == "regra")
    if ruled.height:
        known = {r.get("rule_id") for r in json.loads(Path(rules).read_text("utf8"))["rules"]} if Path(rules).exists() else set()
        unknown = sorted(set(ruled["prova"].drop_nulls().to_list()) - known)
        if unknown:
            problems.append(f"estado regra com prova que não é rule_id de {Path(rules).as_posix()}: {unknown[:3]}")
    if problems:
        raise ValueError("registro de curadoria inválido: " + "; ".join(problems))
    return frame


def _iso_date(value) -> bool:
    text = str(value)
    if len(text) != 10:
        return False
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def replaced_documents(documents: pl.DataFrame) -> pl.DataFrame:
    """The documents of ``documents`` (DOCUMENT_COLUMNS) that have a later version of the same statement in the same list: same company, document type and reference date,
    higher filing_version."""
    statement = ["company_id", "document_type", "reference_date"]
    docs = documents.select(pl.col("document_id").cast(pl.String), *(pl.col(c).cast(pl.String) for c in ("company_id", "document_type")),
                            pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("filing_version").cast(pl.Int64))
    return docs.filter(pl.col("filing_version") < pl.col("filing_version").max().over(statement)).select("document_id").unique()


def carry(found: pl.DataFrame, previous: Optional[pl.DataFrame], decisions: Optional[pl.DataFrame], run_documents: pl.DataFrame, label: str, previous_name: str,
          receipt: Optional[dict] = None) -> pl.DataFrame:
    """The queue: ``found`` (this release's findings) and the findings of the previous queue that are still open, with estado and desde.
    - a finding decided in the registry (revisado_sem_mudanca or regra) leaves the queue; escala_suspeita follows ESCALA_REVISADA_SAI_DA_FILA;
    - a previous finding not found again passes on unless it is linha_nova (LINHA_NOVA_PASSA_ADIANTE), its detector reads the whole panel (DETECTORES_DE_PAINEL_INTEIRO),
      or its document left the release's entries (ENCERRA_QUANDO_DOCUMENTO_SAI): it is not in ``run_documents`` (DOCUMENT_COLUMNS of the run's documents), or a later version
      of the same statement is;
    - desde is the release where the finding first appeared: the previous queue's, else the previous release for a queue written before this column, else ``label``.
    ``receipt``, when given, gets the counts of each path and the decisions of the registry that match no finding of this release or of the previous queue."""
    decisions = decisions if decisions is not None else pl.DataFrame(schema=dict.fromkeys(DECISION_FIELDS, pl.String))
    found = found.select(list(COLUMNS)).cast(COLUMNS)
    rows = found.with_columns(pl.lit(None, pl.String).alias("desde"))
    tally = {"novos": found.height, "carregados": 0, "linha_nova_nao_carregada": 0, "painel_inteiro_nao_carregado": 0, "encerrados_por_documento": 0, "encerrados_por_versao_nova": 0}
    seen = found.select(FINDING)
    if previous is not None and previous.height:
        previous = previous.with_columns(pl.lit(None, pl.String).alias(c) for c in ("estado", "desde") if c not in previous.columns)
        previous = previous.select(*COLUMNS, pl.coalesce(pl.col("desde").cast(pl.String), pl.lit(previous_name)).alias("desde")).cast(COLUMNS)
        seen = pl.concat([seen, previous.select(FINDING)])
        first_seen = previous.select(*FINDING, "desde").sort("desde").unique(FINDING, keep="first")
        rows = rows.drop("desde").join(first_seen, on=FINDING, how="left", nulls_equal=True)
        kept = previous.join(found, on=FINDING, how="anti", nulls_equal=True).unique(FINDING, keep="first", maintain_order=True)
        if not LINHA_NOVA_PASSA_ADIANTE:
            tally["linha_nova_nao_carregada"] = kept.filter(pl.col("detector") == "linha_nova").height
            kept = kept.filter(pl.col("detector") != "linha_nova")
        whole = pl.col("detector").is_in(list(DETECTORES_DE_PAINEL_INTEIRO))
        tally["painel_inteiro_nao_carregado"] = kept.filter(whole).height
        kept = kept.filter(~whole)
        if ENCERRA_QUANDO_DOCUMENTO_SAI:
            present = pl.col("document_id").is_null() | pl.col("document_id").is_in(run_documents["document_id"].cast(pl.String).to_list())
            tally["encerrados_por_documento"] = kept.filter(~present).height
            kept = kept.filter(present)
            later = pl.col("document_id").is_in(replaced_documents(run_documents)["document_id"].to_list()).fill_null(False)
            tally["encerrados_por_versao_nova"] = kept.filter(later).height
            kept = kept.filter(~later)
        tally["carregados"] = kept.height
        rows = pl.concat([rows, kept.select(rows.columns)])
    rows = rows.with_columns(pl.coalesce("desde", pl.lit(label)).alias("desde"))
    rows = rows.join(decisions.select(*FINDING, pl.col("estado").alias("_decisao")), on=FINDING, how="left", nulls_equal=True)
    decided = pl.col("_decisao").is_in(list(DECIDED)).fill_null(False)
    leaves = decided & ((pl.col("detector") != "escala_suspeita") | pl.lit(ESCALA_REVISADA_SAI_DA_FILA))
    tally["fora_por_decisao"] = rows.filter(leaves).height
    rows = rows.filter(~leaves).with_columns(pl.coalesce("_decisao", pl.lit("pendente")).alias("estado")).drop("_decisao")
    rows = rows.select(list(QUEUE_COLUMNS)).cast(QUEUE_COLUMNS).sort("company_id", "reference_date", "detector", "document_id", "detalhe", nulls_last=True)
    # Only decisions read in the previous release's queue must match a finding; older decisions were already applied and their findings left.
    recent = decisions.filter(pl.col("release") == previous_name) if previous_name else decisions
    unmatched = recent.select(FINDING).join(seen, on=FINDING, how="anti", nulls_equal=True).unique().sort(FINDING, nulls_last=True)
    tally["decisoes_sem_achado"] = unmatched.to_dicts()
    if receipt is not None:
        receipt |= tally | {"por_estado": dict(sorted(rows["estado"].value_counts().iter_rows()))}
    return rows
