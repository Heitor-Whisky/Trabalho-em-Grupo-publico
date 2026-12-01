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

Every change outside the companies with a new input must match a rule, or the release stops listing every one that did not; the receipt counts, per rule, the rewritten cells, the changed
columns and the gaps it explains. The same rule must cover every company: a rule file names no company.
"""
import hashlib
import json
from datetime import date
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Optional

import polars as pl

GAP_FAILURES = ("available_value_lost", "became_internal_without_reclassification", "internal_count_increased_for_cause")  # what a rule may do to the gaps of a variable it covers
FIELDS = ("id", "data", "descricao", "decisao", "documentos", "variaveis", "colunas")
COMPANION = ("gap", "gap_cause", "gap_operand", "route_class")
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
        full = path if path.is_absolute() else Path(root) / path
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
        if "dicionario" in rule and not (isinstance(rule["dicionario"], str) and (Path(root) / rule["dicionario"]).is_file()):
            raise RuleError(f"{path}: dicionario tem de ser um CSV do projeto: {rule['dicionario']}")
        _check_derived(path, rule)
        absent = [d for d in rule["documentos"] if not (Path(root) / d).exists()]
        if absent:
            raise RuleError(f"{path}: documentos ausentes do projeto: {absent}")
        if rule["id"] in {r["id"] for r in rules}:
            raise RuleError(f"regra repetida: {rule['id']}")
        rules.append({**rule, "arquivo": path.as_posix(), "sha256": hashlib.sha256(full.read_bytes()).hexdigest()})
    return rules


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


def derived_spec(name: str, rule: dict, field: str):
    """The sources of ``name`` when a derived pattern of ``rule`` matches it, or None."""
    return next((spec for pattern, spec in rule.get(DERIVED[field], {}).items() if fnmatchcase(name, pattern)), None)


def rule_of(name: Optional[str], rules: list, field: str) -> Optional[str]:
    """The id of the first rule that names ``name`` as a direct one, or None. A derived name is never direct (derived_spec)."""
    if name is None:
        return None
    if field == "colunas":
        name = base_name(name)
    return next((r["id"] for r in rules if derived_spec(name, r, field) is None and any(fnmatchcase(name, p) for p in r[field])), None)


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
    (a count per variable and cause) asks for a changed source in its company, and one without a company for a changed source anywhere."""
    out = attach(frame, "variable", rules, "variaveis").with_row_index("_i")
    changed = sources.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("_data"), pl.col("variable").alias("_fonte")).unique()
    for rule in rules:
        wanted = {n: spec for n in frame["variable"].drop_nulls().unique().to_list() if (spec := derived_spec(n, rule, "variaveis"))}
        if not wanted:
            continue
        open_ = out.filter(pl.col("regra").is_null() & pl.col("variable").is_in(list(wanted)))
        hits = []
        for months in sorted({m for spec in wanted.values() for m in spec.get("meses", [0])}):
            pairs = pl.DataFrame([(n, s) for n, spec in wanted.items() if months in spec.get("meses", [0]) for s in spec["fontes"]], schema=["variable", "_fonte"], orient="row")
            cells = open_.join(pairs, on="variable")
            dated = cells.filter(pl.col("company_id").is_not_null() & pl.col("reference_date").is_not_null()).with_columns(_shift(months))
            hits += [dated.join(changed, on=["company_id", "_data", "_fonte"], how="semi")["_i"],
                     cells.filter(pl.col("company_id").is_not_null() & pl.col("reference_date").is_null()).join(changed.select("company_id", "_fonte"), on=["company_id", "_fonte"], how="semi")["_i"],
                     cells.filter(pl.col("company_id").is_null()).join(changed.select("_fonte").unique(), on="_fonte", how="semi")["_i"]]
        found = pl.concat(hits).unique()
        out = out.with_columns(pl.when(pl.col("regra").is_null() & pl.col("_i").is_in(found.implode())).then(pl.lit(rule["id"])).otherwise(pl.col("regra")).alias("regra"))
    return out.drop("_i")


def differs(column: str, schema) -> pl.Expr:
    """``column`` against ``column@novo`` as the lock against the previous panel compares them (panel_release.compare_previous): floats within 1e-9 relative, the rest exactly."""
    a, b = pl.col(f"{column}@novo"), pl.col(column)
    if schema[column].is_float():
        return (a.is_null() != b.is_null()) | ((a - b).abs() > 1e-9 * pl.max_horizontal(a.abs(), b.abs(), pl.lit(1.0)))
    if schema[column].is_nested():
        return a.ne_missing(b)
    return a.cast(pl.String).ne_missing(b.cast(pl.String))


def attach_columns(changes: pl.DataFrame, rules: list, old: pl.DataFrame, new: pl.DataFrame, key: list) -> pl.DataFrame:
    """The lock's changes (coluna, company_id, linhas) with ``regra``: the first rule that names the column (or the column its companion describes) as a direct one; a column
    that rules name as derived is split row by row: each changed row goes to the first rule with a source column that changed in the same company at the same date or the
    rule's ``meses`` before it, and the rows no rule explains stay with a null ``regra``. A margin can move by the EBITDA on one date and by the revenue on another, so no
    single rule has to explain every row of the company. ``old`` and ``new`` are the previous panel and this one, reference_date as text."""
    out = attach(changes, "coluna", rules, "colunas")
    both = old.join(new.select([c for c in new.columns if c in old.columns]), on=key, suffix="@novo")
    moved = {}

    def changed_rows(column):
        if column not in moved:
            moved[column] = both.filter(differs(column, old.schema)).select(key) if column in old.columns and column in new.columns else both.clear().select(key)
        return moved[column]

    derived = {name: [(r["id"], spec) for r in rules if (spec := derived_spec(base_name(name), r, "colunas"))] for name in changes["coluna"].unique().to_list()}
    derived = {name: specs for name, specs in derived.items() if specs}
    if not derived:
        return out
    split = []
    for name, specs in derived.items():
        rows = changed_rows(name).with_columns(pl.col("reference_date").alias("_data"), pl.lit(None, pl.String).alias("regra"))
        for rule_id, spec in specs:
            sources = pl.concat([changed_rows(s).with_columns(_shift(-m)) for s in spec["fontes"] for m in spec.get("meses", [0])]).select("company_id", "_data").unique()
            hit = rows.join(sources.with_columns(pl.lit(True).alias("_hit")), on=["company_id", "_data"], how="left")["_hit"].fill_null(False)
            rows = rows.with_columns(pl.when(pl.col("regra").is_null() & hit).then(pl.lit(rule_id)).otherwise(pl.col("regra")).alias("regra"))
        split.append(rows.group_by("company_id", "regra").agg(pl.len().cast(pl.UInt32).alias("linhas")).with_columns(pl.lit(name).alias("coluna")))
    split = pl.concat(split)
    kept = out.filter(~pl.col("coluna").is_in(list(derived)) | pl.col("regra").is_not_null())
    parts = out.filter(pl.col("coluna").is_in(list(derived)) & pl.col("regra").is_null()).drop("regra", "linhas").join(split, on=["coluna", "company_id"], how="left")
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
    wanted = [c for n in names for c in (n, *SUMMARY[n])]
    both = old.select(*key, *[c for c in wanted if c in old.columns]).join(new.select(*key, *[c for c in wanted if c in new.columns]), on=key, suffix="@novo")
    cells = cells.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    empty = pl.lit([], dtype=pl.List(pl.String))

    def covered(frame, column):
        """Per row of ``frame``, whether every name in ``column`` is covered (an empty list is not)."""
        exploded = frame.select(*key, pl.col(column).alias("variable")).explode("variable").drop_nulls("variable").unique()
        if not exploded.height:
            return frame.select(*key).with_columns(pl.lit(False).alias("_ok"))
        found = cells.join(exploded, on=["company_id", "reference_date", "variable"], how="semi").select("company_id", "reference_date", "variable").with_columns(pl.lit(True).alias("_mudou"))
        marked = attach_cells(exploded.join(found, on=["company_id", "reference_date", "variable"], how="left").with_columns(pl.col("_mudou").fill_null(False)),
                              rules, cells.filter("mudou_valor"))
        derived = lambda n: any(derived_spec(n, r, "variaveis") for r in rules)
        names_derived = [n for n in marked["variable"].unique().to_list() if derived(n)]
        marked = marked.with_columns((pl.col("regra").is_not_null() & (pl.col("_mudou") | pl.col("variable").is_in(names_derived))).alias("_ok"))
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
    frames = [pl.read_csv(Path(root) / r["dicionario"], infer_schema_length=0) for r in rules if r.get("dicionario")]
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
