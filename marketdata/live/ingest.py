"""From the annual CVM archives to candidate accounts: the steps that lived in the version scripts (preparar_v11.py, preparar_v16.py), in one place.

Three steps, the same for a new vintage and for the proof against v17:
1. treat: parser, historical identity and accounting treatment of one annual archive, for the companies of the selection;
2. project: prepare() of one engine stage over a folder of released rows, which gives its candidate accounts and documents;
3. append: new rows after the old ones. A row enters and never leaves: a new version of a document does not erase the earlier one, because CVM keeps only the surviving version.

The non-controlling interest line (2.03.09) is added to every stage by with_minority: only the basic dictionary reads it, so prepare() of the other stages leaves it out.
accounting_controls gives the reviewed rows of new documents, with the catalog of the release.
"""
import json
import shutil
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.services.historical_identity import apply as apply_identity, bindings
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.utils.files import atomic_write_parquet
from marketdata.utils.paths import localizar

POLICY_FILE = Path("data/research/round5/research_policy_v1.json")
REFERENCE = Path("versionado/research/round20/companies_reference_20261103.parquet")  # round19 (v16, v17) plus the Brisanet successor, rule D1 (round20/montar_universo_20261103.py)
SELECTION = Path("versionado/research/round20/selecao_20261103.parquet")
MANIFEST_MODEL = Path("data/research/round5/delivery_manifest.json")
INCLUDED_MODEL = Path("data/research/round5/included_companies.parquet")
SUPPLEMENTS = ["supplement_v11_2", "supplement_v12", "supplement_v16", "supplement_20261103"]
CURATED_OUT = {"125703": "BR_CVM_021148|DFP|2023-03-31|1|125703: ITR do 1T23 da Tenda reenviado como DFP, com os mesmos valores; retirado na v11 "
                         "(versionado/audits/v11_20261004/preparar_v11.py, TENDA_DROP, verificação E06-b); o ITR 125713 fica"}
MINORITY, MINORITY_LABEL = "2.03.09", "Participação dos Acionistas Não Controladores"
DOCUMENT_COLUMNS = ["company_id", "cd_cvm", "cnpj", "document_type", "period_type", "reference_date", "filing_version", "document_key"]
CONTROL_RULES = {"owners_total_without_nci": {"version": "owners-total-without-nci-v12-20261016"}, "equity_supported_by_subaccounts": {"version": "equity-supported-by-subaccounts-v15-20261024"},
                 "mechanical_zero_windows": {"version": "mechanical-zero-windows-v17-20261030"}}


def load_reference(root: Path, targets: set) -> dict:
    """The research reference with only ``targets`` selected, and the rows of the companies that have their own record since v11.2, in memory: the spreadsheet is not edited."""
    policy = json.loads(localizar(root / POLICY_FILE, root).read_text("utf8"))
    supplements = pl.read_parquet(root / REFERENCE).filter(pl.col("source_sheet").is_in(SUPPLEMENTS))
    extra = set(supplements["internal_company_id"])
    service = ReferenceService()
    try:
        reference = service.load(localizar(root / policy["reference"], root), historical_path=localizar(root / policy["historical_identifiers"], root))
    finally:
        service.md.close()
    plain = set(targets) - extra
    found = {c["internal_company_id"] for c in reference["Empresas"] if c.get("internal_company_id") in plain and c.get("resolved_cvm_code")}
    if found != plain:
        raise ValueError(f"companhias sem identidade resolvida na referência: {sorted(plain - found)[:10]}")
    for company in reference["Empresas"]:
        company["selected"] = company.get("internal_company_id") in plain
    for row in reference.get("Identificadores_CVM", []):
        row["selected"] = row.get("internal_company_id") in plain
    keys = set(reference["Empresas"][0])
    for row in supplements.filter(pl.col("internal_company_id").is_in(sorted(targets))).iter_rows(named=True):
        if any(c.get("internal_company_id") == row["internal_company_id"] or c.get("codigo_cvm") == row["codigo_cvm"] for c in reference["Empresas"]):
            raise ValueError(f"{row['internal_company_id']} já está na referência")
        reference["Empresas"].append({k: v for k, v in row.items() if k in keys} | {"selected": True})
    return reference


def treat(path: Path, kind: str, year: int, reference: dict, start: str, end: str) -> Optional[pl.DataFrame]:
    """Canonical rows of one annual archive, or None when it has no row of the selection."""
    codes = sorted({x["codigo_cvm"] for x in bindings(reference)})
    frame = FinancialStatementsParser().parse(path, company_cvm_codes=codes, start_reference_date=start, end_reference_date=end)
    if frame.is_empty():
        return None
    expected = {x["resolved_cvm_code"]: x["cnpj_digits"] for x in reference["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
    if any(expected.get(c) and n != expected[c] for c, n in frame.select("cd_cvm", "cnpj").unique().iter_rows()):
        raise ValueError("identidade CVM/CNPJ divergente")
    frame = apply_identity(frame, reference).with_columns(pl.lit(kind.upper()).alias("document_type"), pl.lit(year).alias("source_archive_year"), pl.lit("all").alias("export_version_mode"))
    frame = frame.filter(pl.col("reference_date").is_between(pl.lit(start), pl.lit(end)))
    return AccountingTreatment().transform(frame)["canonical"]


def write_release_folder(folder: Path, frames: dict, root: Path) -> Path:
    """The folder a stage reads: accounting_released/<name>.parquet, with the manifest and the included companies of the frozen model."""
    released = Path(folder) / "accounting_released"
    released.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        atomic_write_parquet(released / f"{name}.parquet", frame)
    shutil.copyfile(root / MANIFEST_MODEL, Path(folder) / "delivery_manifest.json")
    included = pl.read_parquet(root / INCLUDED_MODEL)
    companies = sorted({c for frame in frames.values() for c in frame["company_id"].unique().to_list()})
    pl.read_parquet(root / SELECTION).filter(pl.col("company_id").is_in(companies)).select(included.columns).cast(included.schema).write_parquet(Path(folder) / "included_companies.parquet")
    return Path(folder)


def project(folder: Path, stage: dict, work: Path) -> tuple:
    """(candidate accounts, documents) of one engine stage over a release folder. Imported here so that the import of this module stays light."""
    from marketdata.services.derived_regeneration import ENGINES

    cfg = json.loads(Path(stage["config"]).read_text("utf8"))
    cfg.pop("preserve_from", None)
    target = Path(work) / stage["name"]
    cfg.update(input=str(folder), output=str(target))
    config = Path(work) / f"{stage['name']}_config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    return ENGINES[stage["engine"]](config).prepare()


def minority_rows(frames: list) -> pl.DataFrame:
    """2.03.09 of released rows, with the filter of prepare() (no equity column of the DMPL), one per canonical_id."""
    from marketdata.services.quarterly_research import document_key_expr

    parts = [f.filter((pl.col("account_code") == MINORITY) & pl.col("equity_column").fill_null("").eq("")).with_columns(pl.col("document_id").cast(pl.String), document_key_expr()) for f in frames]
    rows = pl.concat(parts, how="diagonal_relaxed")
    if rows.height and (set(rows["statement_type"].unique()) != {"BPP"} or set(rows["account_name"].unique()) != {MINORITY_LABEL}):
        raise ValueError("2.03.09: demonstração ou rótulo inesperado")
    return rows.unique("canonical_id", keep="first", maintain_order=True)


def with_minority(accounts: pl.DataFrame, minority: pl.DataFrame) -> pl.DataFrame:
    """The candidates of a stage with the 2.03.09 rows of their documents, with their columns and document metadata: the candidates decide which documents exist."""
    return pl.concat([accounts, rows_for(accounts, minority)])


def rows_for(accounts: pl.DataFrame, rows: pl.DataFrame) -> pl.DataFrame:
    """The released ``rows`` of the documents of a candidates file that it does not hold yet, with its columns, types and document metadata."""
    meta = accounts.group_by("document_id").agg([pl.col(c).first() for c in DOCUMENT_COLUMNS])
    own = rows.join(meta.select("document_id"), on="document_id", how="semi").filter(~pl.col("canonical_id").is_in(accounts["canonical_id"].implode()))
    return own.drop(DOCUMENT_COLUMNS).join(meta, on="document_id").select(accounts.columns).cast(accounts.schema)


def changed_components(old: dict, new: dict) -> dict:
    """The components of ``new`` whose rule is not that of ``old``: the lines they read may be missing from candidates projected with ``old``."""
    return {name: rule for name, rule in new["components"].items() if rule != old["components"].get(name) and rule.get("names")}


def changed_projection(old: dict, new: dict) -> list:
    """The lines that the balance readings turned on by ``new`` (balance_evidence) need and ``old`` did not project: [(statements, prefix)]."""
    from marketdata.analytics.balance_evidence import projection

    before = projection(old)
    return [p for p in projection(new) if p not in before]


def reading_documents(paths: list, dictionary: dict) -> dict:
    """{prefix: document_ids} where a balance reading of ``dictionary`` can act, for the lines of ``changed_projection``. Whole, the two sections of the liabilities
    are 9 million rows, four times the candidates: the preparation passed 12 GB (24/12/2026). The conditions are those of the readings themselves
    (balance_evidence): a debt parent at zero with a filled line below it, a line of the other obligations with the name of a debt, a line with the name of supplier
    finance (also at zero, which has its own cause), a company with the note read. The debt line itself is a candidate already, so the other documents keep their cause."""
    from marketdata.analytics import balance_evidence as reading

    policy = {k: dictionary[k] for k in (reading.CASH, reading.DEBT, reading.OTHER, reading.NOTE, reading.SUPPLIER) if reading.enabled(dictionary, k)}
    code, value, keys = pl.col("account_code"), pl.col("analytic_value"), ["document_id", "consolidated", "end_date", "section"]
    below = lambda parents: pl.any_horizontal([code.str.starts_with(p + ".") for p in parents])
    others = [p for group in reading.OTHER_PARENTS.values() for p in group]
    noted = lambda rows, key: rows.filter(pl.col("company_id").is_in(sorted({n["company_id"] for n in policy[key].get("notes") or []}))).select("document_id").unique().collect()
    held, acting, zero, filled = [], [], [], []
    for path in paths:
        rows = pl.scan_parquet(path).with_columns(pl.col("document_id").cast(pl.String), code.str.slice(0, 4).alias("section"))
        liabilities = rows.filter(pl.col("statement_type").eq("BPP") & pl.col("section").is_in(list(reading.OTHER_PARENTS)))
        if reading.CASH in policy:
            held.append(noted(rows, reading.CASH))
        if reading.NOTE in policy:
            acting += [noted(rows, reading.NOTE).with_columns(pl.lit(s).alias("section")) for s in reading.OTHER_PARENTS]
        if reading.DEBT in policy:
            zero.append(liabilities.filter(code.is_in(list(reading.DEBT_PARENTS)) & value.eq(0)).select(keys).unique().collect())
            filled.append(liabilities.filter(below(reading.DEBT_PARENTS) & value.ne(0)).select(keys).unique().collect())
        for key, where in ((reading.OTHER, below(others) & value.gt(0)), (reading.SUPPLIER, pl.lit(True))):
            if key in policy:
                found = liabilities.filter(where).select("document_id", "section", "account_name").unique().collect()
                names = [n for n in found["account_name"].unique().to_list() if reading.name_matches(n, policy[key])]
                acting.append(found.filter(pl.col("account_name").is_in(names)).select("document_id", "section"))
    if zero:
        acting.append(pl.concat(zero).join(pl.concat(filled), on=keys, how="semi").select("document_id", "section"))
    acting = pl.concat(acting) if acting else pl.DataFrame(schema={"document_id": pl.String, "section": pl.String})
    out = {s: sorted(acting.filter(pl.col("section") == s)["document_id"].unique().to_list()) for s in reading.OTHER_PARENTS}
    held = sorted(pl.concat(held)["document_id"].unique().to_list()) if held else []
    return out | {reading.FINAL_BALANCE: held, reading.INVESTMENTS: held}


def component_rows(paths: list, rules: dict, lines=(), documents: Optional[dict] = None) -> pl.DataFrame:
    """Released rows that a component rule reads (and the ``lines`` of ``changed_projection``, only of ``documents`` by prefix when given), with the filter of prepare()
    (no equity column of the DMPL), one per canonical_id: the same projection as AdvancedResearch.prepare for these rules."""
    from marketdata.analytics.account_labels import enabled, normalized_label, normalized_label_expression
    from marketdata.services.quarterly_research import document_key_expr

    predicate = pl.lit(False)
    for rule in rules.values():
        label, names = pl.col("account_name"), sorted(rule["names"])
        if enabled(rule):
            label, names = normalized_label_expression(label, rule["description_normalization"]), sorted({normalized_label(n, rule["description_normalization"]) for n in names})
        term = pl.col("statement_type").is_in(rule["statements"]) & label.is_in(names)
        if rule.get("code"):
            term &= pl.col("account_code") == rule["code"]
        if rule.get("prefix"):
            term &= pl.col("account_code").str.starts_with(rule["prefix"])
        predicate |= term
    for statements, prefix in lines:
        code = pl.col("account_code")
        term = pl.col("statement_type").is_in(list(statements)) & ((code == prefix) | code.str.starts_with(prefix + "."))
        predicate |= term if documents is None else term & pl.col("document_id").cast(pl.String).is_in(documents[prefix])
    parts = [pl.scan_parquet(p).filter(predicate & pl.col("equity_column").fill_null("").eq("")).with_columns(pl.col("document_id").cast(pl.String), document_key_expr()).collect() for p in paths]
    rows = pl.concat(parts, how="diagonal_relaxed")
    if rows.unique(["canonical_id", "analytic_value", "quality_status"]).height != rows["canonical_id"].n_unique():
        raise ValueError("componentes: canonical_id com valores diferentes entre arquivos")
    return rows.unique("canonical_id", keep="first", maintain_order=True)


DOCUMENTARY_ACTIONS = ("restrict", "mark_not_reported_window")  # rules that take a row out without a value
JUDGED_BEFORE_RULES = "reconciliation_judged_before_documentary_rule"
# Decision of 11/12/2026 (004448, ITR 3T26): an equation that fails with the document's own values keeps restricting the terms no documentary rule reaches,
# instead of the rule taking it out of judgement. A rule of the live controls, outside the engine, so that the engine's code identity does not move. Off until
# the controls of every document are done again with it: a vintage stops when the policy differs from the earlier controls (vintage.ledger_policy).
RECONCILIATION_BEFORE_RULES = {"version": "reconciliacao-antes-das-regras-20261211"}
LIVE_KEYS = ("reconciliation_before_documentary_rules",)  # the keys of LIVE_CONTROL_RULES, which the engine does not read
LIVE_CONTROL_RULES = {"reconciliation_before_documentary_rules": RECONCILIATION_BEFORE_RULES}  # on since 11/12/2026 (decision on the card, proof in POLICY_PROOFS)


def control_policy() -> dict:
    """What the controls of a live preparation are written with: the engine's keys and the live ones."""
    return CONTROL_RULES | LIVE_CONTROL_RULES


def validated_rules(catalog: dict) -> None:
    """Stops at a malformed or repeated rule of the catalog, as the controls do when they read it."""
    from marketdata.services.accounting_controls import AccountingControls

    AccountingControls(catalog, dict(CONTROL_RULES))


def accounting_controls(frame: pl.DataFrame, catalog: dict, basic_config: dict, comparison_allowance: dict, live: Optional[dict] = None) -> pl.DataFrame:
    """Reviewed rows of released documents, with the rules of the catalog."""
    from marketdata.services.accounting_controls import AccountingControls

    live = LIVE_CONTROL_RULES if live is None else live
    policy = {"precision_evidence": basic_config.get("precision_evidence", {}), "comparison_allowance": comparison_allowance, **CONTROL_RULES}
    accounts = AccountingControls(catalog, policy).transform(frame)["accounts"]
    bad = accounts.filter(pl.col("treatment_timeline").str.contains("correction_precondition_conflict|correction_rule_conflict"))
    if bad.height:
        raise ValueError(f"controles: {bad.height} linhas com conflito de regra")
    documentary = {r["rule_id"] for r in catalog.get("rules", []) if r.get("action", "correct") in DOCUMENTARY_ACTIONS}
    if live.get("reconciliation_before_documentary_rules") and documentary and accounts.height:
        rest = catalog | {"rules": [r for r in catalog["rules"] if r["rule_id"] not in documentary]}
        before = AccountingControls(rest, policy).transform(frame)["accounts"]
        own = before if not rest["rules"] else AccountingControls(catalog | {"rules": []}, policy).transform(frame)["accounts"]
        accounts = judged_before_rules(accounts, before, own)
    return accounts


def judged_before_rules(after: pl.DataFrame, before: pl.DataFrame, own: pl.DataFrame) -> pl.DataFrame:
    """``after`` with the restrictions of the equations judged without the rules that empty a row (``before``). At each date of a row's timeline that no
    approved rule reaches, a reconciliation restriction that ``after`` lacks is added, with the warning JUDGED_BEFORE_RULES, when the same equation fails
    both in ``before`` and with the document's own values, without any rule (``own``). ``before`` alone is not enough: it holds the corrected values next to the
    wrong ones that a rule empties, and an equation can fail only because of that mixture (24/12/2026, 024783, DFP 2021: 3.11 corrected and 3.09 emptied).
    Without an emptying rule active in a group ``after`` and ``before`` are the same, so only the groups those rules reach can change."""
    earlier, original = (dict(x.select("canonical_id", "treatment_timeline").iter_rows()) for x in (before, own))
    failed = "accounting_reconciliation_divergence"
    changed = {}
    for canonical_id, text in after.select("canonical_id", "treatment_timeline").iter_rows():
        steps, moved = json.loads(text), False
        judgements = [json.loads(x[canonical_id]) for x in (earlier, original)]
        for step in steps:
            if step.get("applied_rule_ids") or step["quality_status"] == failed:
                continue
            prior = [[x for x in judged if x["available_date"] <= step["available_date"]][-1:] for judged in judgements]
            if not all(x and x[0]["quality_status"] == failed for x in prior):
                continue
            broken = [n for n in prior[0][0]["control_restrictions"] if n in prior[1][0]["control_restrictions"]]
            if broken:
                step.update(analytic_value=None, quality_status=failed,
                            control_restrictions=step["control_restrictions"] + [n for n in broken if n not in step["control_restrictions"]],
                            control_warnings=step["control_warnings"] + [JUDGED_BEFORE_RULES])
                moved = True
        if moved:
            changed[canonical_id] = (json.dumps(steps, ensure_ascii=False), steps[-1])
    if not changed:
        return after
    ids = list(changed)
    last = pl.DataFrame({"canonical_id": ids, "_timeline": [changed[i][0] for i in ids], "_status": [changed[i][1]["quality_status"] for i in ids],
                         "_restrictions": [changed[i][1]["control_restrictions"] for i in ids], "_warnings": [changed[i][1]["control_warnings"] for i in ids],
                         "_value_null": [changed[i][1]["analytic_value"] is None for i in ids]},
                        schema_overrides={"_restrictions": pl.List(pl.String), "_warnings": pl.List(pl.String)})
    out = after.join(last, on="canonical_id", how="left", maintain_order="left")
    hit = pl.col("_timeline").is_not_null()
    nulled = hit & pl.col("_value_null")
    columns = [pl.when(hit).then(pl.col("_timeline")).otherwise(pl.col("treatment_timeline")).alias("treatment_timeline"),
               pl.when(hit).then(pl.col("_status")).otherwise(pl.col("quality_status")).alias("quality_status"),
               pl.when(hit).then(pl.col("_restrictions")).otherwise(pl.col("control_restrictions")).alias("control_restrictions"),
               pl.when(hit).then(pl.col("_warnings")).otherwise(pl.col("control_warnings")).alias("control_warnings")]
    columns += [pl.when(nulled).then(None).otherwise(pl.col(name)).alias(name) for name in ("analytic_value", "value_treated", "effective_normalization_factor") if name in after.columns]
    return out.with_columns(columns).select(after.columns)


def append(old_path: Path, added: pl.DataFrame, label: str) -> pl.DataFrame:
    """Old rows first and unchanged, new rows after them, sorted by canonical_id: the rows come from group_by and join, which keep no order, and the engine
    lists the accounts of a calculation_json in the order it reads them, so the same rows in another order changed the text and its hashes (025070, rodadas 2 e 2b)."""
    old = pl.read_parquet(old_path)
    # a column with no value, or an integer of another width, takes the old file's type (strict: a value that does not fit stops here); a wider type would change
    # the old rows' column. Any other difference of type stops below, with the columns named.
    added = added.select(old.columns)
    fit = {c: old.schema[c] for c in old.columns if added.schema[c] != old.schema[c]
           and (added.schema[c] == pl.Null or (added.schema[c].is_integer() and old.schema[c].is_integer()))}
    added = added.cast(fit, strict=True) if fit else added
    new = pl.concat([old, added.sort("canonical_id", maintain_order=True)], how="vertical_relaxed")
    if new.schema != old.schema or new["canonical_id"].is_duplicated().any() or not new.head(old.height).equals(old):
        raise ValueError(f"{label}: linhas anteriores alteradas ou canonical_id repetido: {_append_failure(old, added, new)}")
    return new


def _append_failure(old: pl.DataFrame, added: pl.DataFrame, new: pl.DataFrame) -> dict:
    """What broke an append, for the message: the columns whose type changed, the repeated canonical_ids (and whether the old rows have them)."""
    types = {c: f"{old.schema[c]} -> {new.schema[c]} (novas: {added.schema[c]})" for c in old.columns if new.schema[c] != old.schema[c]}
    repeated = new.filter(pl.col("canonical_id").is_duplicated())["canonical_id"].unique().sort()
    known = set(old["canonical_id"].to_list())
    return {"tipos": types, "repetidos": repeated.len(), "repetidos_nas_anteriores": sum(1 for c in repeated.to_list() if c in known),
            "exemplos": added.filter(pl.col("canonical_id").is_in(repeated.head(5).to_list())).select(
                [c for c in ("canonical_id", "document_id", "account_code", "statement_type", "start_date", "end_date") if c in added.columns]).to_dicts()}
