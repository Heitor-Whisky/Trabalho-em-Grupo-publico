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
        absent = [d for d in rule["documentos"] if not (Path(root) / d).exists()]
        if absent:
            raise RuleError(f"{path}: documentos ausentes do projeto: {absent}")
        if rule["id"] in {r["id"] for r in rules}:
            raise RuleError(f"regra repetida: {rule['id']}")
        rules.append({**rule, "arquivo": path.as_posix(), "sha256": hashlib.sha256(full.read_bytes()).hexdigest()})
    return rules


def rule_of(name: Optional[str], rules: list, field: str) -> Optional[str]:
    """The id of the first rule whose ``field`` patterns match ``name``, or None."""
    if name is None:
        return None
    return next((r["id"] for r in rules if any(fnmatchcase(name, p) for p in r[field])), None)


def attach(frame: pl.DataFrame, column: str, rules: list, field: str) -> pl.DataFrame:
    """``frame`` with a ``regra`` column: the rule that covers the name in ``column``, or null."""
    names = frame[column].unique().to_list()
    lookup = pl.DataFrame({column: names, "regra": [rule_of(n, rules, field) for n in names]}, schema={column: frame.schema[column], "regra": pl.String})
    return frame.join(lookup, on=column, how="left", nulls_equal=True)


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
