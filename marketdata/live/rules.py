"""Rule changes: a release whose cells change because a rule changed, not because a document arrived.

    python -m marketdata atualizar publicar <rotulo> --regra <arquivo.json> [--regra <outro.json>] [--so-montar]

A live release only expects changes of the companies with a new input, and pit_no_rewrite stops on any first-reported cell that changed although its value was known before the previous
release. That is right for documents and wrong for a rule: a new reading of the cash flow statement changes old cells of almost every company without any new document. A rule file
names what the rule may change, and the release accepts a change outside the companies with a new input only when a rule covers it:

- ``id``, ``data`` (ISO date of the researcher's decision), ``descricao``, ``decisao`` (who decided, and how) and ``documentos`` (files of the project that prove and describe it);
- ``variaveis``: patterns (fnmatch, case-sensitive) of the lineage variables the rule may change, for pit_no_rewrite and the gap lock;
- ``colunas``: patterns of the panel columns the rule may change, for the lock against the previous panel.

- ``dicionario`` (optional): a CSV with the panel dictionary's columns for the variables the rule creates; the release appends it to the previous
  dictionary (deliver's ``dictionary_supplement``), and a variable that repeats stops it.
- ``derivadas`` (optional): {pattern: {"fontes": [variables], "meses": [0, 12]}}, variables that change only as a consequence of another one, such as a margin of a revenue the
  rule changed. A cell of a derived variable is covered only when one of its sources changed in the same company, at the same date or ``meses`` before it (default [0]). The
  source may have changed by any rule or document. A name that matches a derived pattern of a rule is never a direct variable of that rule, so ``ebitda*`` in ``variaveis``
  does not let ``ebitda_margin`` change when only the revenue changed.
- ``colunas_derivadas`` (optional): the same, {pattern: {"fontes": [columns], "meses": [...]}}, for the panel columns, row by row: a derived column of a company is covered
  only when every row of it that changed has a source column that changed in the same company, at the same date or ``meses`` before it.

The companion columns of a variable (``X__gap``, ``X__gap_cause``, ``X__gap_operand``, ``X__route_class``, panel_delivery._derived_columns) follow the rule that covers ``X``.
The summary columns (SUMMARY) list variables of a row, and several rules can change one: a row's change is covered when every variable that entered or left the list is
covered by a rule in that cell (its own cell changed, or, for a derived one, a source of it), and the columns computed from that list (core_internal_gap_count from
core_internal_gap_variables, for example) follow it (summary_changes).

- ``marcas`` (optional): texts of the cell's own lineage that name the rule's mechanism (a cause or decision code such as ``route_conflict_accumulated_route``, a
  document number): the calculation of the new run (update.LINEAGE_MARK_COLUMNS: calculation_json, formula, calculation_route, calculation_warnings, reasons,
  hypotheses_json), the documents of the cell on either side (component_documents) and the run's integration receipt
  (integration_recipe_changes). A rule with marks covers a cell only when its name matches and one of the marks is in that lineage, and it is tried before the rules
  without marks: several rules decided on the same day change the same names (``*_ttm``), and the receipt must count each cell under the rule that changed it, not the
  first whose pattern matches. A derived cell of a rule with marks needs a source cell carrying the same marks; a panel column follows its lineage cell, row by row.
  A cell without any mark takes those of the changed cells its own formula reads, along the chain (inherited_marks), as far as the rule names the variable.
- ``causas`` (optional, with ``marcas``): gap causes (gap_diagnostics) the rule produces; a gap-lock row of a covered name with one of these causes follows the rule
  even without a date (the per-cause count).
- ``so_data`` (optional, true, with ``marcas``): the rule moves only when a value is known, so it covers a cell only when nothing
  but its date changed, and never another date of the series.
- ``so_epoca`` (optional, true): the rule only acts on the point-in-time view, so no pattern of ``colunas`` nor derived column reads only restated columns.

Every change outside the companies with a new input must match a rule, or the release stops listing every one that did not; the receipt counts, per rule, the rewritten cells, the changed
columns and the gaps it explains. The same rule must cover every company: a rule file names no company.
"""
import hashlib
import json
import re
from datetime import date
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.analytics.knowledge_quarters import quarter_end
from marketdata.services.profit_identity import ROUTE_NAMES
from marketdata.utils.paths import localizar

GAP_FAILURES = ("available_value_lost", "became_internal_without_reclassification", "internal_count_increased_for_cause")  # what a rule may do to the gaps of a variable it covers
MARKS, CAUSES, DATE_ONLY, EPOCH_ONLY = "marcas", "causas", "so_data", "so_epoca"
FIELDS = ("id", "data", "descricao", "decisao", "documentos", "variaveis", "colunas")
COMPANION = ("gap", "gap_cause", "gap_operand", "route_class")
HYPOTHESIS_COMPANION = ("dda_scope", "source", "intangible", "extended_items", "outside", "concession_works")  # what the delivery says of the variable's own cell (panel_release)
SUMMARY = {"core_internal_gap_variables": ("core_internal_gap_count",),
           "variables_known_later": ("last_component_available_from", "has_values_known_after_cutoff", "knowledge_date_after_next_observation"),
           "variables_mixed_scope": ("has_mixed_scope_rolling_values",)}
SUMMARY_RULE = "resumo"


class RuleError(ValueError):
    """A rule file that does not say what it changes, or why."""


def load(paths, root: Path) -> list:
    """The rule files, checked: every field, a unique id, an ISO date, existing documents and non-empty pattern lists. Each rule carries its file and sha256."""
    rules = []
    for path in paths or []:
        path = Path(path)
        full = localizar(path if path.is_absolute() else Path(root) / path, root)  # data/x ou versionado/x (13/12/2026)
        try:
            rule = json.loads(full.read_text("utf8"))
        except (OSError, ValueError) as error:
            raise RuleError(f"arquivo de regra ilegível: {path}: {error}") from None
        missing = [f for f in FIELDS if not rule.get(f)]
        if missing:
            raise RuleError(f"{path}: faltam {missing}")
        if "companhias" in rule or "company_id" in rule:
            raise RuleError(f"{path}: uma regra vale para todas as companhias e não lista companhia")
        try:
            date.fromisoformat(rule["data"])
        except ValueError:
            raise RuleError(f"{path}: data fora do formato AAAA-MM-DD: {rule['data']}") from None
        for field in ("documentos", "variaveis", "colunas"):
            if not isinstance(rule[field], list) or not all(isinstance(x, str) and x for x in rule[field]):
                raise RuleError(f"{path}: {field} tem de ser uma lista de textos")
        if "dicionario" in rule and not (isinstance(rule["dicionario"], str) and localizar(Path(root) / rule["dicionario"], root).is_file()):
            raise RuleError(f"{path}: dicionario tem de ser um CSV do projeto: {rule['dicionario']}")
        _check_derived(path, rule)
        for field in (MARKS, CAUSES):
            if field in rule and not _texts(rule[field]):
                raise RuleError(f"{path}: {field} tem de ser uma lista de textos")
        if CAUSES in rule and MARKS not in rule:
            raise RuleError(f"{path}: causas só valem numa regra com marcas")
        if DATE_ONLY in rule and (rule[DATE_ONLY] is not True or MARKS not in rule):
            raise RuleError(f"{path}: {DATE_ONLY} só aceita true, numa regra com marcas")
        if EPOCH_ONLY in rule:
            restated = [c for c in rule["colunas"] if c.endswith("_restated")]
            restated += [c for c, v in rule.get("colunas_derivadas", {}).items() if all(f.endswith("_restated") for f in v["fontes"])]
            if rule[EPOCH_ONLY] is not True or restated:
                raise RuleError(f"{path}: {EPOCH_ONLY} só aceita true, sem coluna da visão reapresentada: {restated}")
        absent = [d for d in rule["documentos"] if not localizar(Path(root) / d, root).exists()]
        if absent:
            raise RuleError(f"{path}: documentos ausentes do projeto: {absent}")
        if rule["id"] in {r["id"] for r in rules}:
            raise RuleError(f"regra repetida: {rule['id']}")
        rules.append({**rule, "arquivo": path.as_posix(), "sha256": hashlib.sha256(full.read_bytes()).hexdigest()})
    return [r for r in rules if marked(r)] + [r for r in rules if not marked(r)]  # a rule with marks is tried first


def marked(rule: dict) -> bool:
    return bool(rule.get(MARKS))


ANY_MARK = "qualquer"  # rule_of's marks: every rule by its name alone (what to read), not which rule covers a cell


DERIVED = {"variaveis": "derivadas", "colunas": "colunas_derivadas"}


def _check_derived(path, rule: dict) -> None:
    for field in DERIVED.values():
        derived = rule.get(field, {})
        if not isinstance(derived, dict) or not all(isinstance(v, dict) and _texts(v.get("fontes")) and set(v) <= {"fontes", "meses"}
                                                   and isinstance(v.get("meses", [0]), list) and all(isinstance(m, int) and m >= 0 for m in v.get("meses", [0])) for v in derived.values()):
            raise RuleError(f"{path}: {field} tem de ser {{padrão: {{\"fontes\": [nomes], \"meses\": [inteiros >= 0]}}}}")


def _texts(value) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(x, str) and x for x in value)


def base_name(name: str) -> str:
    """The column a companion column describes (``revenue_ttm__gap`` -> ``revenue_ttm``); any other name as it is."""
    head, _, tail = name.rpartition("__")
    return head if head and tail in COMPANION else name


def cell_name(column: str) -> str:
    """The lineage variable whose cell a panel column shows or describes: base_name's, and the variable of a column that says how its value was made
    (``ebitda_ttm__dda_scope`` -> ``ebitda_ttm``), where the marks are."""
    name = base_name(column)
    head, _, tail = name.rpartition("__")
    return head if head and tail in HYPOTHESIS_COMPANION else name


def derived_spec(name: str, rule: dict, field: str):
    """The sources of ``name`` when a derived pattern of ``rule`` matches it, or None."""
    return next((spec for pattern, spec in rule.get(DERIVED[field], {}).items() if fnmatchcase(name, pattern)), None)


ACCEPTED = ROUTE_NAMES["S"]  # a twelve-month cell worked out from the four accepted quarters
CROSS_ROW = re.compile(r"(\w+)\(t\)/\1\(t-(\d+)q\)-1")  # panel_growth.cross_row_for_key
COPY = re.compile(r"explicit_alias_(\w+)")  # a cell that repeats another of the same date: net_debt_ebitda is net_debt_ebitda_identified
# the check of the accounting basis failed and emptied the value (analytics/accounting_basis)
UNPROVEN_BASIS = {"accounting_basis_unproven_after_restatement", "accounting_basis_context_insufficient", "incompatible_comparative_accounting_basis"}
# the owners' profit is the total profit of the same window, or was emptied because its split no longer adds up to that total (services/accounting_controls)
OWNERS_SIGNS = {"owners_equal_total_no_nci_proven", "accounting_reconciliation_divergence"}


DDA = re.compile(r"dda_(income|estimated)_(quarter|ttm)")  # the D&A chosen between the value-added statement and the cash flow (analytics/estimated_ebitda)


def _dda_read(day: str, name: str) -> set:
    """What a chosen D&A compares, whether it ends with a value or empty for a known disagreement: both candidates of the window and, in twelve months, those of the four quarters
    (a disagreement in one of them holds the year). The formula there is a code that names none."""
    kind, window = DDA.fullmatch(name).groups()
    names = ["dda_dva", "dda_dfc_candidate", *(["dda_income"] if kind == "estimated" else [])]
    quarters = [quarter_end(day, -i) for i in range(4)] if window == "ttm" else [day]
    return {(day, f"{n}_{window}") for n in names} | {(q, f"{n}_quarter") for q in quarters for n in names}


def cells_read(day: str, name: str, lineage: list) -> Optional[set]:
    """The (reference_date, variable) a cell reads, itself left out, from ``lineage``, (formula, route, reasons and warnings) of the cell in each run, or None when no formula names what
    it reads (a code such as net_debt_over_positive_EBITDA_TTM)."""
    read, written = set(), False
    for formula, route, notes in lineage:
        if name.startswith("net_income_owners_") and OWNERS_SIGNS & set(notes or []):
            written = True
            read.add((day, name.replace("_owners_", "_total_", 1)))
        if DDA.fullmatch(name):
            written = True
            read |= _dda_read(day, name)
        if ACCEPTED in (route, formula):
            written = True
            read |= {(quarter_end(day, -i), name.removesuffix("_ttm") + "_quarter") for i in range(4)}
        elif formula and (cross := CROSS_ROW.fullmatch(formula)):
            written = True
            read |= {(day, cross[1]), (quarter_end(day, -int(cross[2])), cross[1])}
        elif formula and (copy := COPY.fullmatch(formula)):
            written = True
            read.add((day, copy[1]))
        elif formula and re.search(r"[(/+]", formula):
            written = True
            read |= {(day, n) for n in re.findall(r"\w+", formula)}
    return read - {(day, name)} if written else None


def _reached(known: dict, changed: set, lineage: list, carried: set, allowed) -> dict:
    """{cell: causes} of the ``changed`` cells outside ``carried`` that read, by their own formula (cells_read), a cell of ``known`` ({cell: causes}), followed to the end of the
    chain. ``allowed(variable, causes)`` keeps the causes that may reach a variable."""
    told = {}
    for frame in lineage:
        for *cell, formula, route, notes in frame.select("company_id", "reference_date", "variable", "formula", "calculation_route", "_avisos").iter_rows():
            if tuple(cell) in changed and tuple(cell) not in carried:
                told.setdefault(tuple(cell), []).append((formula, route, notes))
    waiting = {cell: {(cell[0], *source) for source in cells_read(cell[1], cell[2], lines) or ()} & changed for cell, lines in told.items()}
    known, reached = dict(known), {}
    while True:
        new = {cell: found for cell, sources in waiting.items() if cell not in reached and (found := allowed(cell[2], {r for s in sources for r in known.get(s, ())}))}
        if not new:
            return reached
        reached |= new
        known |= new


def inherited_marks(marks: pl.DataFrame, moved: pl.DataFrame, lineage: list, rules: list) -> pl.DataFrame:
    """``marks`` (lineage_marks) plus the cells that carry none but read, by their own formula, a cell a rule with marks changed: an average, a ratio or a sum of quarters is
    worked out after the rule and does not carry its mark. The chain is followed to the end. ``moved``: the cells whose value changed (company_id, reference_date, variable);
    ``lineage``: frames with their formula, calculation_route and ``_avisos`` (reasons and warnings), one per run. A rule reaches only the variables it names."""
    key = ["company_id", "reference_date", "variable"]
    mine = [r for r in rules if marked(r)]
    if not marks.height or not mine:
        return marks
    changed = set(moved.select(key).rows())
    known = {tuple(row[:3]): set(row[3]) for row in marks.select(*key, "_marcas").iter_rows() if tuple(row[:3]) in changed}
    names = {n: {r["id"] for r in mine if derived_spec(n, r, "variaveis") or any(fnmatchcase(n, p) for p in r["variaveis"])} for n in moved["variable"].unique().to_list()}
    reached = _reached(known, changed, lineage, set(marks.select(key).rows()), lambda name, found: found & names[name])
    if not reached:
        return marks
    return pl.concat([marks, pl.DataFrame([(*cell, sorted(found)) for cell, found in sorted(reached.items())], schema=marks.schema, orient="row")])


def read_from(roots: set, changed: pl.DataFrame, lineage: list) -> set:
    """``roots`` plus the ``changed`` cells that read one of them by their own formula, followed to the end (tuples of company_id, reference_date, variable)."""
    cells = set(changed.select("company_id", "reference_date", "variable").rows())
    return roots | set(_reached({r: {True} for r in roots}, cells, lineage, roots, lambda name, found: found))


def rule_of(name: Optional[str], rules: list, field: str, marks=None) -> Optional[str]:
    """The id of the first rule that names ``name`` as a direct one, or None. A derived name is never direct (derived_spec). A rule with marks counts only when its id is
    in ``marks`` (the rules whose marks the cell's lineage carries; None: none does), or with ANY_MARK."""
    if name is None:
        return None
    if field == "colunas":
        name = base_name(name)
    fits = lambda r: not marked(r) or marks == ANY_MARK or (marks is not None and r["id"] in marks)
    return next((r["id"] for r in rules if fits(r) and derived_spec(name, r, field) is None and any(fnmatchcase(name, p) for p in r[field])), None)


def lineage_marks(cells: pl.DataFrame, rules: list) -> pl.DataFrame:
    """(company_id, reference_date, variable, _marcas): for cells with a ``_texto`` (their lineage as text), the ids of the rules with marks whose name matches the
    variable and one of whose marks is in the text. Cells without any are left out."""
    key = ["company_id", "reference_date", "variable"]
    mine = [r for r in rules if marked(r)]
    schema = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "_marcas": pl.List(pl.String)}
    if not mine or not cells.height:
        return pl.DataFrame(schema=schema)
    names = cells["variable"].unique().to_list()
    hits = []
    for rule in mine:
        wanted = [n for n in names if derived_spec(n, rule, "variaveis") is not None or any(fnmatchcase(n, p) for p in rule["variaveis"])]
        if not wanted:
            continue
        found = cells.filter(pl.col("variable").is_in(wanted) & pl.any_horizontal(*[pl.col("_texto").str.contains(m, literal=True) for m in rule[MARKS]]))
        hits.append(found.select(*key).unique().with_columns(pl.lit(rule["id"]).alias("_regra")))
    if not hits:
        return pl.DataFrame(schema=schema)
    return pl.concat(hits).group_by(key).agg(pl.col("_regra").unique().sort().alias("_marcas")).cast(schema)


def _with_marks(frame: pl.DataFrame, rules: list, sources: pl.DataFrame) -> pl.DataFrame:
    """``frame`` with ``_marcas``: its own, or those of the same cell in ``sources`` (dated rows), plus the rules whose ``causas`` hold the row's ``cause``."""
    if "_marcas" in frame.columns:
        return frame
    empty = pl.lit([], dtype=pl.List(pl.String))
    out = frame.with_columns(empty.alias("_marcas"))
    if "_marcas" in sources.columns and sources.height:
        cells = sources.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", pl.col("_marcas").alias("_m"))
        cells = cells.filter(pl.col("_m").list.len() > 0).group_by("company_id", "reference_date", "variable").agg(pl.col("_m").explode().drop_nulls().unique())
        out = (out.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("_d"))
               .join(cells.rename({"reference_date": "_d"}), on=["company_id", "_d", "variable"], how="left")
               .with_columns(pl.col("_m").fill_null(empty).alias("_marcas")).drop("_d", "_m"))
    if "cause" in frame.columns:
        for rule in rules:
            if rule.get(CAUSES):
                out = out.with_columns(pl.when(pl.col("cause").is_in(rule[CAUSES])).then(pl.col("_marcas").list.concat(pl.lit([rule["id"]])))
                                       .otherwise(pl.col("_marcas")).alias("_marcas"))
    return out


def attach(frame: pl.DataFrame, column: str, rules: list, field: str) -> pl.DataFrame:
    """``frame`` with a ``regra`` column: the rule that names the value of ``column`` as a direct one, or null. Derived names: attach_cells and attach_columns."""
    names = frame[column].unique().to_list()
    lookup = pl.DataFrame({column: names, "regra": [rule_of(n, rules, field) for n in names]}, schema={column: frame.schema[column], "regra": pl.String})
    return frame.join(lookup, on=column, how="left", nulls_equal=True)


def _shift(months: int) -> pl.Expr:
    """reference_date ``months`` before (or after, when negative), at the month's end, as text: the date of a source the cell reads."""
    date = pl.col("reference_date").cast(pl.String).str.slice(0, 10).str.to_date()
    return (date.dt.offset_by(f"{-months}mo").dt.month_end() if months else date).cast(pl.String).alias("_data")


def attach_cells(frame: pl.DataFrame, rules: list, sources: pl.DataFrame) -> pl.DataFrame:
    """Cells (company_id, reference_date, variable) with ``regra``: the first rule that names the variable as a direct one, or as a derived one with a source in ``sources``
    (company_id, reference_date, variable: the cells whose value changed) in the same company, at the same date or the rule's ``meses`` before it. A gap-lock row without a date
    (a count per variable and cause) asks for a changed source in its company, and one without a company for a changed source anywhere. A rule with marks (MARKS) covers a cell
    only when the cell carries them (its ``_marcas``, those of the same cell in ``sources``, or its ``cause`` in the rule's CAUSES), and a derived cell of it only through a
    source cell that carries them."""
    own = "_marcas" in frame.columns
    out = _with_marks(frame, rules, sources)
    pairs = out.select("variable", "_marcas").unique()
    lookup = pairs.with_columns(pl.Series("regra", [rule_of(n, rules, "variaveis", set(m or [])) for n, m in pairs.iter_rows()], dtype=pl.String))
    out = out.join(lookup, on=["variable", "_marcas"], how="left", nulls_equal=True).with_row_index("_i")
    for rule in rules:
        wanted = {n: spec for n in frame["variable"].drop_nulls().unique().to_list() if (spec := derived_spec(n, rule, "variaveis"))}
        if not wanted:
            continue
        mine = sources.filter(pl.col("_marcas").list.contains(rule["id"])) if marked(rule) and "_marcas" in sources.columns else sources if not marked(rule) else sources.clear()
        changed = mine.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("_data"), pl.col("variable").alias("_fonte")).unique()
        open_ = out.filter(pl.col("regra").is_null() & pl.col("variable").is_in(list(wanted)))
        hits = [open_.filter(pl.col("_marcas").list.contains(rule["id"]))["_i"]] if marked(rule) else []
        for months in sorted({m for spec in wanted.values() for m in spec.get("meses", [0])}):
            pairs = pl.DataFrame([(n, s) for n, spec in wanted.items() if months in spec.get("meses", [0]) for s in spec["fontes"]], schema=["variable", "_fonte"], orient="row")
            cells = open_.join(pairs, on="variable")
            dated = cells.filter(pl.col("company_id").is_not_null() & pl.col("reference_date").is_not_null()).with_columns(_shift(months))
            hits += [dated.join(changed, on=["company_id", "_data", "_fonte"], how="semi")["_i"],
                     cells.filter(pl.col("company_id").is_not_null() & pl.col("reference_date").is_null()).join(changed.select("company_id", "_fonte"), on=["company_id", "_fonte"], how="semi")["_i"],
                     cells.filter(pl.col("company_id").is_null()).join(changed.select("_fonte").unique(), on="_fonte", how="semi")["_i"]]
        found = pl.concat(hits).unique()
        out = out.with_columns(pl.when(pl.col("regra").is_null() & pl.col("_i").is_in(found.implode())).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
    return out.drop("_i") if own else out.drop("_i", "_marcas")


GAP_COMPANION = ("gap", "gap_cause", "gap_operand", "route_class")  # companions whose class follows the whole series of the variable


def series_rules(cells: Optional[pl.DataFrame], rules: list) -> pl.DataFrame:
    """(company_id, variable, _regra_serie): the first rule that covers some changed cell of the company and variable (attach_cells over ``cells``, update.rewrite_gate's
    sources_out with ``_marcas``). A gap class or cause is a property of the series: a rule that creates or empties a value at its edge moves the class of every gap of it
    (leading, trailing, internal, never), and a gap next to it may change cause (R5e, 12/12/2026).
    A cell that only changed its reasons speaks for itself alone, and so does a rule that only moves dates (DATE_ONLY): neither moves another date of the series."""
    schema = {"company_id": pl.String, "variable": pl.String, "_regra_serie": pl.String}
    if cells is None or not cells.height:
        return pl.DataFrame(schema=schema)
    if "campo_unico" in cells.columns:
        cells = cells.filter(pl.col("campo_unico").ne_missing("reasons"))
    rules = [r for r in rules if not r.get(DATE_ONLY)]
    key = [c for c in ("company_id", "reference_date", "variable", "_marcas") if c in cells.columns]
    moved = cells.filter("mudou_valor") if "mudou_valor" in cells.columns else cells
    covered = attach_cells(cells.select(key).unique(), rules, moved).filter(pl.col("regra").is_not_null())
    return covered.sort("reference_date").group_by("company_id", "variable", maintain_order=True).agg(pl.col("regra").first().alias("_regra_serie")).cast(schema)


NEIGHBOUR_FAILURE, NEIGHBOUR_MONTHS = "became_internal_without_reclassification", 12


def neighbour_gaps(gate: pl.DataFrame, rules: list, sources: pl.DataFrame) -> pl.DataFrame:
    """A gap that became internal only because a cell of the same company and variable gained a value next to it: the gap-lock row of failure NEIGHBOUR_FAILURE still
    without ``regra`` follows the rule that covers that cell (attach_cells over ``sources``, the cells whose value changed), when the cell is at most NEIGHBOUR_MONTHS away.
    A rule that fills a twelve-month value of 2011-09 creates the growth of 2012-09, and the empty growth of 2012-12 is now between two values (R5e, 12/12/2026)."""
    open_ = gate.filter((pl.col("failure") == NEIGHBOUR_FAILURE) & pl.col("regra").is_null() & pl.col("company_id").is_not_null() & pl.col("reference_date").is_not_null())
    if not open_.height or not sources.height:
        return gate
    cells = sources.filter(pl.col("variable").is_in(open_["variable"].unique().implode()) & pl.col("company_id").is_in(open_["company_id"].unique().implode()))
    if not cells.height:
        return gate
    cells = attach_cells(cells.select([c for c in ("company_id", "reference_date", "variable", "_marcas") if c in cells.columns]), rules, sources).filter(pl.col("regra").is_not_null())
    day = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date()
    near = (open_.with_row_index("_r").join(cells.select("company_id", "variable", pl.col("reference_date").alias("_vizinha"), pl.col("regra").alias("_regra")),
                                            on=["company_id", "variable"])
            .filter((day("_vizinha") >= day("reference_date").dt.offset_by(f"-{NEIGHBOUR_MONTHS}mo"))
                    & (day("_vizinha") <= day("reference_date").dt.offset_by(f"{NEIGHBOUR_MONTHS}mo")))
            .sort("_r", "_vizinha").group_by("_r", maintain_order=True).agg(pl.col("_regra").first()))
    if not near.height:
        return gate
    keyed = ["company_id", "reference_date", "variable", "failure"]
    found = open_.with_row_index("_r").join(near, on="_r").select(*keyed, "_regra")
    return (gate.join(found, on=keyed, how="left", nulls_equal=True)
            .with_columns(pl.coalesce("regra", "_regra").alias("regra")).drop("_regra"))


def differs(column: str, schema) -> pl.Expr:
    """``column`` against ``column@novo`` as the lock against the previous panel compares them (panel_release.compare_previous): floats within 1e-9 relative, the rest exactly."""
    a, b = pl.col(f"{column}@novo"), pl.col(column)
    if schema[column].is_float():
        return (a.is_null() != b.is_null()) | ((a - b).abs() > 1e-9 * pl.max_horizontal(a.abs(), b.abs(), pl.lit(1.0)))
    if schema[column].is_nested():
        return a.ne_missing(b)
    return a.cast(pl.String).ne_missing(b.cast(pl.String))


def attach_columns(changes: pl.DataFrame, rules: list, old: pl.DataFrame, new: pl.DataFrame, key: list, cells: Optional[pl.DataFrame] = None) -> pl.DataFrame:
    """The lock's changes (coluna, company_id, linhas) with ``regra``: the first rule that names the column (or the column its companion describes) as a direct one; a column
    that rules name as derived is split row by row: each changed row goes to the first rule with a source column that changed in the same company at the same date or the
    rule's ``meses`` before it, and the rows no rule explains stay with a null ``regra``. A margin can move by the EBITDA on one date and by the revenue on another, so no
    single rule has to explain every row of the company. ``old`` and ``new`` are the previous panel and this one, reference_date as text. A column a rule with marks names
    is split too: a row goes to that rule when the lineage cell of the same company, date and variable (``cells``, with ``_marcas``: update.rewrite_gate's sources_out)
    carries its marks, and the other rows go to the rules without marks as above."""
    out = attach(changes, "coluna", rules, "colunas")
    both = old.join(new.select([c for c in new.columns if c in old.columns]), on=key, suffix="@novo")
    moved = {}
    marks = (cells.filter(pl.col("_marcas").list.len() > 0).select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", "_marcas")
             if cells is not None and "_marcas" in cells.columns else None)

    def changed_rows(column):
        if column not in moved:
            moved[column] = both.filter(differs(column, old.schema)).select(key) if column in old.columns and column in new.columns else both.clear().select(key)
        return moved[column]

    def marked_rows(column, rule_id):
        """Rows of ``column`` that changed and whose lineage cell carries the marks of ``rule_id``."""
        if marks is None:
            return changed_rows(column).clear()
        mine = marks.filter((pl.col("variable") == cell_name(column)) & pl.col("_marcas").list.contains(rule_id)).select("company_id", "reference_date")
        return changed_rows(column).join(mine, on=key, how="semi")

    def marked_cells(column, rule_id):
        """Dates of the lineage cells of ``column`` that carry the marks of ``rule_id``, in the panel or not (a source twelve months before the first row of a company)."""
        if marks is None:
            return pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String})
        return marks.filter((pl.col("variable") == cell_name(column)) & pl.col("_marcas").list.contains(rule_id)).select("company_id", "reference_date").unique()

    names = changes["coluna"].unique().to_list()
    series = series_rules(cells, rules) if cells is not None and "_marcas" in cells.columns else None
    gap_names = {n for n in names if n.rpartition("__")[0] and n.rpartition("__")[2] in GAP_COMPANION} if series is not None and series.height else set()
    derived = {name: [(r, spec) for r in rules if (spec := derived_spec(base_name(name), r, "colunas"))] for name in names}
    derived = {name: specs for name, specs in derived.items() if specs}
    direct_marked = {name: [r for r in rules if marked(r) and derived_spec(base_name(name), r, "colunas") is None and any(fnmatchcase(base_name(name), p) for p in r["colunas"])]
                     for name in names}
    direct_marked = {name: found for name, found in direct_marked.items() if found}
    open_gaps = set(out.filter(pl.col("coluna").is_in(sorted(gap_names)) & pl.col("regra").is_null())["coluna"].to_list())
    split_names = set(derived) | set(direct_marked) | open_gaps
    if not split_names:
        return out
    split = []
    for name in sorted(split_names):
        rows = changed_rows(name).with_columns(pl.col("reference_date").alias("_data"), pl.lit(None, pl.String).alias("regra"))
        for rule in direct_marked.get(name, []):
            hit = rows.join(marked_rows(name, rule["id"]).with_columns(pl.lit(True).alias("_hit")), on=key, how="left")["_hit"].fill_null(False)
            rows = rows.with_columns(pl.when(pl.col("regra").is_null() & hit).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
        plain = rule_of(name, rules, "colunas")
        if plain is not None:
            rows = rows.with_columns(pl.col("regra").fill_null(pl.lit(plain)))
        for rule, spec in derived.get(name, []):
            if marked(rule):  # the cell's own lineage carries the marks (a value that moved by its knowledge date, not by a source)
                own = rows.join(marked_rows(name, rule["id"]).with_columns(pl.lit(True).alias("_hit")), on=key, how="left")["_hit"].fill_null(False)
                rows = rows.with_columns(pl.when(pl.col("regra").is_null() & own).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
            pick = (lambda s: marked_cells(s, rule["id"])) if marked(rule) else changed_rows
            sources = pl.concat([pick(s).with_columns(_shift(-m)) for s in spec["fontes"] for m in spec.get("meses", [0])]).select("company_id", "_data").unique()
            hit = rows.join(sources.with_columns(pl.lit(True).alias("_hit")), on=["company_id", "_data"], how="left")["_hit"].fill_null(False)
            rows = rows.with_columns(pl.when(pl.col("regra").is_null() & hit).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
        cause_column = base_name(name) + "__gap_cause"
        if name.rpartition("__")[2] in ("gap", "gap_cause", "gap_operand") and cause_column in new.columns:
            # the row's new gap cause is one the rule produces: the class, the cause and the operand of that gap follow the rule
            for rule in rules:
                if rule.get(CAUSES) and (derived_spec(base_name(name), rule, "colunas") is not None or any(fnmatchcase(base_name(name), p) for p in rule["colunas"])):
                    now = rows.join(new.select(*key, pl.col(cause_column).alias("_causa")), on=key, how="left")["_causa"]
                    rows = rows.with_columns(pl.when(pl.col("regra").is_null() & now.is_in(rule[CAUSES])).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
        if name in gap_names:
            # the series of the variable, or of a source a rule derives it from (a growth's gap follows its twelve-month value)
            names_ = [base_name(name)] + [f for r in rules if (spec := derived_spec(base_name(name), r, "colunas")) for f in spec["fontes"]]
            found = (series.filter(pl.col("variable").is_in(names_)).with_columns(pl.col("variable").replace_strict({n: i for i, n in enumerate(names_)}, return_dtype=pl.Int64).alias("_ordem"))
                     .sort("_ordem").group_by("company_id", maintain_order=True).agg(pl.col("_regra_serie").first()))
            rows = rows.join(found, on="company_id", how="left").with_columns(pl.coalesce("regra", "_regra_serie").alias("regra")).drop("_regra_serie")
        split.append(rows.group_by("company_id", "regra").agg(pl.len().cast(pl.UInt32).alias("linhas")).with_columns(pl.lit(name).alias("coluna")))
    split = pl.concat(split)
    redo = set(direct_marked) | open_gaps
    kept = out.filter(~pl.col("coluna").is_in(sorted(split_names)) | (pl.col("regra").is_not_null() & ~pl.col("coluna").is_in(sorted(redo))))
    parts = (out.filter(pl.col("coluna").is_in(sorted(split_names)) & (pl.col("regra").is_null() | pl.col("coluna").is_in(sorted(redo))))
             .drop("regra", "linhas").join(split, on=["coluna", "company_id"], how="left"))
    # a change the lock counted that the row comparison did not find stays unexplained
    parts = parts.with_columns(pl.col("linhas").fill_null(0))
    return pl.concat([kept, parts.select(kept.columns)]).sort("coluna", "company_id")


def summary_changes(old: pl.DataFrame, new: pl.DataFrame, rules: list, key: list, cells: pl.DataFrame) -> pl.DataFrame:
    """(coluna, company_id, regra, linhas) for the summary columns: per company and column, ``regra`` is SUMMARY_RULE when every changed row is covered, else null. ``cells``
    (company_id, reference_date, variable, mudou_valor) are the lineage cells that changed (update.rewrite_gate's sources_out). A variable of a row is covered when its cell
    changed and a rule names it as a direct one, or when a rule names it as derived and a source of it changed (attach_cells). A list column's row is covered when every
    variable that entered or left it is; a column computed from the list (SUMMARY) is covered on a row where the list changed and was covered, or, on a row where the list
    did not change (a later availability date of a variable already in it), when some variable of the list is covered."""
    names = [c for c in SUMMARY if c in old.columns]
    series = series_rules(cells, rules) if "_marcas" in cells.columns else pl.DataFrame(schema={"company_id": pl.String, "variable": pl.String, "_regra_serie": pl.String})
    wanted = [c for n in names for c in (n, *SUMMARY[n])]
    both = old.select(*key, *[c for c in wanted if c in old.columns]).join(new.select(*key, *[c for c in wanted if c in new.columns]), on=key, suffix="@novo")
    cells = cells.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    empty = pl.lit([], dtype=pl.List(pl.String))

    def covered(frame, column):
        """Per row of ``frame``, whether every name in ``column`` is covered (an empty list is not)."""
        exploded = frame.select(*key, pl.col(column).alias("variable")).explode("variable").drop_nulls("variable").unique()
        if not exploded.height:
            return frame.select(*key).with_columns(pl.lit(False).alias("_ok"))
        own = ["company_id", "reference_date", "variable", *(["_marcas"] if "_marcas" in cells.columns else [])]  # a cell whose date alone moved is in no source: its own marks
        found = cells.join(exploded, on=["company_id", "reference_date", "variable"], how="semi").select(own).with_columns(pl.lit(True).alias("_mudou"))
        marked = attach_cells(exploded.join(found, on=["company_id", "reference_date", "variable"], how="left").with_columns(pl.col("_mudou").fill_null(False)),
                              rules, cells.filter("mudou_valor"))
        derived = lambda n: any(derived_spec(n, r, "variaveis") for r in rules)
        names_derived = [n for n in marked["variable"].unique().to_list() if derived(n)]
        marked = marked.with_columns((pl.col("regra").is_not_null() & (pl.col("_mudou") | pl.col("variable").is_in(names_derived))).alias("_ok"))
        if series.height:  # a gap list moves with the series: a variable whose series a rule changed in the company (series_rules) is covered at every date
            sources_of = {n: [n] + [f for r in rules if (spec := derived_spec(n, r, "variaveis")) for f in spec["fontes"]] for n in marked["variable"].unique().to_list()}
            pairs = pl.DataFrame([(n, f) for n, fs in sources_of.items() for f in fs], schema={"variable": pl.String, "_fonte": pl.String}, orient="row")
            hit = (marked.select("company_id", "variable").unique().join(pairs, on="variable")
                   .join(series.rename({"variable": "_fonte"}), on=["company_id", "_fonte"], how="semi").select("company_id", "variable").with_columns(pl.lit(True).alias("_serie")))
            marked = (marked.join(hit, on=["company_id", "variable"], how="left")
                      .with_columns((pl.col("_ok") | pl.col("_serie").fill_null(False)).alias("_ok")).drop("_serie"))
        return frame.select(*key).join(marked.group_by(key).agg(pl.col("_ok").all()), on=key, how="left").with_columns(pl.col("_ok").fill_null(False))

    rows = []
    for name in names:
        a, b = pl.col(name).cast(pl.List(pl.String)).fill_null(empty), pl.col(f"{name}@novo").cast(pl.List(pl.String)).fill_null(empty)
        moved = both.with_columns(pl.concat_list(a.list.set_difference(b), b.list.set_difference(a)).alias("_saiu_entrou")).filter(pl.col("_saiu_entrou").list.len() > 0)
        ok = covered(moved, "_saiu_entrou")
        still = both.join(moved.select(key), on=key, how="anti").with_columns(b.alias("_lista"))
        kept = covered(still.filter(pl.col("_lista").list.len() > 0), "_lista").with_columns(pl.col("_ok").alias("_ok_lista")).drop("_ok")
        for column in (name, *[c for c in SUMMARY[name] if c in old.columns and f"{c}@novo" in both.columns]):
            if column == name:
                diff = ok.select(*key, "_ok").join(moved.select(key), on=key)
            else:
                x, y = pl.col(column), pl.col(f"{column}@novo")
                diff = (both.filter(x.cast(pl.String).ne_missing(y.cast(pl.String))).select(key).join(ok.select(*key, "_ok"), on=key, how="left")
                        .join(kept, on=key, how="left").with_columns(pl.coalesce("_ok", "_ok_lista", pl.lit(False)).alias("_ok")))
            rows.append(diff.join(both.select(key), on=key).group_by("company_id").agg(pl.len().cast(pl.UInt32).alias("linhas"), pl.col("_ok").all().alias("_ok"))
                        .with_columns(pl.lit(column).alias("coluna")))
    if not rows:
        return pl.DataFrame(schema={"coluna": pl.String, "company_id": pl.String, "regra": pl.String, "linhas": pl.UInt32})
    return (pl.concat(rows).with_columns(pl.when(pl.col("_ok")).then(pl.lit(SUMMARY_RULE)).alias("regra"))
            .select("coluna", "company_id", "regra", "linhas").sort("coluna", "company_id"))


def dictionary_supplement(rules: list, root: Path, target: Path) -> Optional[Path]:
    """The rules' dictionary CSVs in one file for deliver, or None when no rule creates a variable. Columns must agree; deliver checks repeats."""
    frames = [pl.read_csv(localizar(Path(root) / r["dicionario"], root), infer_schema_length=0) for r in rules if r.get("dicionario")]
    if not frames:
        return None
    pl.concat(frames, how="vertical").write_csv(target)
    return target


def cause(rules: list) -> str:
    return "mudança de regra: " + ", ".join(f"{r['id']} ({r['data']})" for r in rules)


def receipt(rules: list, rewrites: dict, columns: pl.DataFrame, gaps: pl.DataFrame) -> list:
    """Per rule: its file, sha256 and decision, and what it changed in this release."""
    return [{"id": r["id"], "data": r["data"], "decisao": r["decisao"], "arquivo": r["arquivo"], "sha256": r["sha256"], "documentos": r["documentos"],
             "reescritas_pit": rewrites.get(r["id"], 0),
             "linhas_de_colunas_mudadas": int(columns.filter(pl.col("regra") == r["id"])["linhas"].sum()),
             "colunas_mudadas": sorted(set(columns.filter(pl.col("regra") == r["id"])["coluna"].to_list())),
             "falhas_de_lacuna_explicadas": gaps.filter(pl.col("regra") == r["id"]).height}
            for r in rules]
